"""Explicitly configured translation providers; no implicit network or downloads."""
from abc import ABC, abstractmethod
import json
import os
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


class TranslationError(RuntimeError):
    def __init__(self, category):
        super().__init__(category)
        self.category = category


class TranslationProvider(ABC):
    provider_id = "abstract"
    supported_pairs = frozenset({("ta", "en"), ("hi", "en"), ("en", "ta"), ("en", "hi")})

    @abstractmethod
    def translate(self, text, source_language, target_language):
        raise NotImplementedError


class DisabledTranslationProvider(TranslationProvider):
    provider_id = "disabled"

    def translate(self, text, source_language, target_language):
        raise TranslationError("provider_unavailable")


class HttpJsonTranslationProvider(TranslationProvider):
    """Opt-in adapter for a configured HTTPS JSON provider.

    Request: {"text":..., "source_language":"ta", "target_language":"en"}
    Response: {"translated_text":"..."}
    Complaint content leaves this application only when the operator explicitly
    enables this provider and configures an HTTPS endpoint and credential.
    """
    provider_id = "http_json"

    def __init__(self, endpoint, token, timeout=8.0, allow_local_http=False):
        self.endpoint = endpoint.strip() if isinstance(endpoint, str) else ""
        self.token = token.strip() if isinstance(token, str) else ""
        self.timeout = min(max(float(timeout), 0.5), 15.0)
        self.allow_local_http = bool(allow_local_http)

    @property
    def ready(self):
        if not self.endpoint or not self.token:
            return False
        if self.endpoint.startswith("https://"):
            return True
        return self.allow_local_http and self.endpoint.startswith(("http://127.0.0.1", "http://localhost"))

    def translate(self, text, source_language, target_language):
        if (source_language, target_language) not in self.supported_pairs:
            raise TranslationError("unsupported_direction")
        if not self.ready:
            raise TranslationError("provider_unavailable")
        payload = json.dumps({"text": text, "source_language": source_language,
                              "target_language": target_language}).encode("utf-8")
        request = Request(self.endpoint, data=payload, method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self.token}",
        })
        last_category = "provider_error"
        for attempt in range(2):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    if response.status != 200:
                        raise TranslationError("provider_error")
                    result = json.loads(response.read(256_000).decode("utf-8"))
                translated = result.get("translated_text") if isinstance(result, dict) else None
                if not isinstance(translated, str) or not translated.strip() or len(translated) > 20_000:
                    raise TranslationError("invalid_output")
                return translated.strip()
            except TranslationError:
                raise
            except TimeoutError:
                last_category = "timeout"
            except (URLError, OSError, ValueError, json.JSONDecodeError):
                last_category = "provider_error"
            if attempt == 0:
                time.sleep(0.1)
        raise TranslationError(last_category)


class IndicTrans2LocalProvider(TranslationProvider):
    """Optional local IndicTrans2 distilled provider; loads only local weights."""
    provider_id = "indictrans2_local"
    _language_tags = {"ta": "tam_Taml", "hi": "hin_Deva", "en": "eng_Latn"}

    def __init__(self, indic_to_english_path="", english_to_indic_path="", timeout=8.0):
        self.paths = {"indic_en": Path(indic_to_english_path) if indic_to_english_path else None,
                      "en_indic": Path(english_to_indic_path) if english_to_indic_path else None}
        self.timeout = min(max(float(timeout), 0.5), 15.0)
        self._models = {}

    @property
    def ready(self):
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # noqa: F401
            from IndicTransToolkit.processor import IndicProcessor  # noqa: F401
        except ImportError:
            return False
        # Submission processing needs only the Indic-to-English checkpoint.
        # The reverse checkpoint is optional until localized output is added.
        path = self.paths["indic_en"]
        return path is not None and path.is_dir()

    def _load(self, direction):
        if direction in self._models:
            return self._models[direction]
        path = self.paths[direction]
        if path is None or not path.is_dir():
            raise TranslationError("provider_unavailable")
        try:
            import torch
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            from IndicTransToolkit.processor import IndicProcessor
            tokenizer = AutoTokenizer.from_pretrained(str(path), trust_remote_code=True, local_files_only=True)
            model = AutoModelForSeq2SeqLM.from_pretrained(str(path), trust_remote_code=True, local_files_only=True)
            model.eval()
            processor = IndicProcessor(inference=True)
            self._models[direction] = (torch, tokenizer, model, processor)
            return self._models[direction]
        except Exception:
            raise TranslationError("provider_unavailable") from None

    def translate(self, text, source_language, target_language):
        if (source_language, target_language) not in self.supported_pairs:
            raise TranslationError("unsupported_direction")
        direction = "indic_en" if target_language == "en" else "en_indic"
        torch, tokenizer, model, processor = self._load(direction)
        try:
            src, tgt = self._language_tags[source_language], self._language_tags[target_language]
            prepared = processor.preprocess_batch([text], src_lang=src, tgt_lang=tgt)
            inputs = tokenizer(prepared, truncation=True, max_length=512, padding="longest", return_tensors="pt")
            with torch.inference_mode():
                generated = model.generate(**inputs, max_new_tokens=256, num_beams=2, do_sample=False)
            decoded = tokenizer.batch_decode(generated, skip_special_tokens=True, clean_up_tokenization_spaces=True)
            result = processor.postprocess_batch(decoded, lang=tgt)
        except Exception:
            raise TranslationError("provider_error") from None
        if not result or not isinstance(result[0], str) or not result[0].strip():
            raise TranslationError("invalid_output")
        return result[0].strip()


def create_translation_provider(config=None):
    config = config or os.environ
    enabled = str(config.get("CIVICPULSE_TRANSLATION_ENABLED", "false")).lower() == "true"
    provider_name = str(config.get("CIVICPULSE_TRANSLATION_PROVIDER", "disabled")).lower()
    if not enabled or provider_name == "disabled":
        return DisabledTranslationProvider()
    timeout = config.get("CIVICPULSE_TRANSLATION_TIMEOUT_SECONDS", 8)
    if provider_name == "http_json":
        return HttpJsonTranslationProvider(
            config.get("CIVICPULSE_TRANSLATION_HTTP_URL", ""),
            config.get("CIVICPULSE_TRANSLATION_HTTP_TOKEN", ""),
            timeout,
            str(config.get("CIVICPULSE_TRANSLATION_ALLOW_LOCAL_HTTP", "false")).lower() == "true",
        )
    if provider_name == "indictrans2_local":
        return IndicTrans2LocalProvider(
            config.get("CIVICPULSE_INDIC_EN_MODEL_PATH", ""),
            config.get("CIVICPULSE_EN_INDIC_MODEL_PATH", ""), timeout,
        )
    return DisabledTranslationProvider()
