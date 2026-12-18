from ai_engine.multilingual.language import detect_language, normalize_unicode
from ai_engine.multilingual.preprocessing import process_complaint
from ai_engine.multilingual.translation import IndicTrans2LocalProvider, TranslationError
from ai_engine.duplicates import find_duplicates
from ai_engine.clustering import cluster_complaints


class FakeTranslator:
    provider_id = "test-double"
    ready = True

    def translate(self, text, source_language, target_language):
        assert target_language == "en"
        return {"தமிழ்நீர்": "Water leak", "தெருவில் நீர்": "Water is leaking on street",
                "पानी की समस्या": "Water problem", "सड़क पर पानी": "Water on road"}.get(text, "Translated complaint text")


def test_language_detection_supported_scripts_and_ambiguity():
    assert detect_language("The road is broken near my home").language == "en"
    assert detect_language("குடிநீர் குழாய் உடைந்துள்ளது").language == "ta"
    assert detect_language("मेरे घर में पानी नहीं है").language == "hi"
    assert detect_language("पानी water समस्या").language == "hi"
    assert detect_language("संस्कृत वाक्य").language == "und"
    assert detect_language("").status == "empty"
    assert detect_language("road broken", "", "ta").status == "user_selected"
    assert normalize_unicode("  e\u0301  ") == "é"


def test_english_bypasses_translation_and_indic_preserves_original():
    english = process_complaint("Water issue", "The pipe is broken near the park")
    assert english["ready_for_ai"] is True
    assert english["translation_status"] == "not_required"
    assert english["processed_description"] == "The pipe is broken near the park"
    tamil = process_complaint("தமிழ்நீர்", "தெருவில் நீர்", provider=FakeTranslator())
    assert tamil["detected_language"] == "ta"
    assert tamil["processed_description"] == "Water is leaking on street"
    assert tamil["translation_status"] == "translated"
    hindi = process_complaint("पानी की समस्या", "सड़क पर पानी", provider=FakeTranslator())
    assert hindi["detected_language"] == "hi"
    assert hindi["translation_status"] == "translated"


def test_translation_unavailable_and_invalid_output_require_review():
    failed = process_complaint("தமிழ்நீர்", "தெருவில் நீர்")
    assert not failed["ready_for_ai"]
    assert failed["translation_status"] == "unavailable"

    class Invalid(FakeTranslator):
        def translate(self, *_args):
            return "<script>   </script>"

    invalid = process_complaint("தமிழ்நீர்", "தெருவில் நீர்", provider=Invalid())
    assert not invalid["ready_for_ai"]
    assert invalid["translation_status"] == "invalid_output"

    class Broken(FakeTranslator):
        def translate(self, *_args):
            raise RuntimeError("private provider detail")

    broken = process_complaint("தமிழ்நீர்", "தெருவில் நீர்", provider=Broken())
    assert broken["translation_status"] == "provider_error"
    assert "private" not in str(broken)


def test_provider_error_category_is_safe():
    class TimeoutProvider(FakeTranslator):
        def translate(self, *_args):
            raise TranslationError("timeout")

    result = process_complaint("தமிழ்நீர்", "தெருவில் நீர்", provider=TimeoutProvider())
    assert result["translation_failure_category"] == "timeout"


def test_local_runtime_is_unavailable_without_ct2_files_and_long_inputs_are_rejected():
    provider = IndicTrans2LocalProvider()
    assert provider.ready is False
    try:
        provider.translate("पानी", "hi", "en")
    except TranslationError as error:
        assert error.category == "provider_unavailable"
    else:
        raise AssertionError("Local CT2 provider must remain unavailable without the runtime files")

    configured = IndicTrans2LocalProvider("D:/FiveStackRuntime/models/missing-ct2-model")
    try:
        configured.translate("x" * 10_001, "hi", "en")
    except TranslationError as error:
        assert error.category == "input_too_long"
    else:
        raise AssertionError("Long inputs must not be silently truncated")


def test_validated_english_representations_support_cross_language_candidates():
    historical = [{
        "complaint_id": "CP-1", "title": "தெருவில் நீர்", "description": "குழாய் கசிகிறது",
        "detected_language": "ta", "processed_title": "Water pipe leak",
        "processed_description": "Water leaking on the main street", "location_name": "Main Road",
        "latitude": 12.0, "longitude": 80.0, "created_at": "2026-01-01T10:00:00Z",
        "department_name": "Water Supply", "priority": "High",
    }]
    incoming = {
        "complaint_id": "CP-2", "title": "पानी की समस्या", "description": "सड़क पर पानी बह रहा है",
        "detected_language": "hi", "processed_title": "Water pipe leak",
        "processed_description": "Water leaking on the main street", "location_name": "Main Road",
        "latitude": 12.001, "longitude": 80.001, "created_at": "2026-01-01T11:00:00Z",
        "department_name": "Water Supply", "priority": "Medium",
    }
    assert find_duplicates(incoming, historical)[0]["complaint_id"] == "CP-1"
    groups = cluster_complaints([*historical, incoming])
    assert groups and groups[0]["complaint_ids"] == ["CP-1", "CP-2"]
    legacy = [{**historical[0], "detected_language": "und", "processed_title": None, "processed_description": None}]
    assert find_duplicates(incoming, legacy) == []
    assert cluster_complaints([*legacy, incoming]) == []
