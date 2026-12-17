"""Conservative Unicode-script and lightweight language identification."""
from dataclasses import asdict, dataclass
import re
import unicodedata


SUPPORTED = {"en", "ta", "hi"}
HINDI_MARKERS = {
    "\u0939\u0948", "\u0939\u0948\u0902", "\u0925\u093e", "\u0925\u0940", "\u0925\u0947",
    "\u0915\u093e", "\u0915\u0940", "\u0915\u0947", "\u0915\u094b", "\u0928\u0939\u0940\u0902",
    "\u0914\u0930", "\u092e\u0947\u0902", "\u0938\u0947", "\u092a\u0930", "\u092e\u0941\u091d\u0947",
    "\u091a\u093e\u0939\u093f\u090f", "\u092a\u093e\u0928\u0940", "\u0938\u0921\u093c\u0915", "\u092c\u093f\u091c\u0932\u0940",
}
ENGLISH_MARKERS = {"the", "is", "are", "was", "were", "water", "road", "power", "please", "near", "leak", "broken", "issue", "street", "help", "my", "and", "not"}
ROMANIZED_MARKERS = {"hai", "hain", "nahi", "nahin", "paani", "sadak", "bijli", "kuudi", "thanni"}


@dataclass(frozen=True)
class LanguageDetection:
    language: str
    script: str
    status: str
    confidence: float | None

    def as_dict(self):
        return asdict(self)


def normalize_unicode(text):
    if not isinstance(text, str):
        return ""
    return " ".join(unicodedata.normalize("NFC", text).split())


def _script_counts(text):
    tamil = devanagari = latin = other = 0
    for char in text:
        code = ord(char)
        if 0x0B80 <= code <= 0x0BFF:
            tamil += 1
        elif 0x0900 <= code <= 0x097F:
            devanagari += 1
        elif "LATIN" in unicodedata.name(char, "") and char.isalpha():
            latin += 1
        elif char.isalpha():
            other += 1
    return tamil, devanagari, latin, other


def detect_language(title="", description="", language_hint=None):
    text = normalize_unicode(f"{title or ''} {description or ''}")
    tamil, devanagari, latin, other = _script_counts(text)
    scripts = [name for count, name in ((tamil, "Tamil"), (devanagari, "Devanagari"), (latin, "Latin"), (other, "Other")) if count]
    script = "+".join(scripts) if scripts else "Unknown"
    if not text:
        return LanguageDetection("und", script, "empty", None)
    if tamil and devanagari:
        return LanguageDetection("und", script, "ambiguous_mixed_script", None)
    if language_hint is not None:
        if language_hint not in SUPPORTED:
            return LanguageDetection("und", script, "unsupported_hint", None)
        if (language_hint == "ta" and devanagari) or (language_hint == "hi" and tamil):
            return LanguageDetection("und", script, "hint_script_mismatch", None)
        if language_hint == "en" and (tamil or devanagari or other):
            return LanguageDetection("und", script, "hint_script_mismatch", None)
        return LanguageDetection(language_hint, script, "user_selected", 1.0)
    if tamil:
        return LanguageDetection("ta", script, "script_detected", 0.99)
    if devanagari:
        hits = sum(marker in text for marker in HINDI_MARKERS)
        if hits:
            return LanguageDetection("hi", script, "hindi_markers_detected", min(0.95, 0.75 + hits * 0.04))
        return LanguageDetection("und", script, "ambiguous_devanagari", None)
    if other:
        return LanguageDetection("und", script, "unsupported_script", None)
    words = set(re.findall(r"[a-z]+", text.lower()))
    if words & ROMANIZED_MARKERS:
        return LanguageDetection("und", script, "possible_romanized_language", None)
    if latin and words & ENGLISH_MARKERS:
        return LanguageDetection("en", script, "english_markers_detected", 0.9)
    return LanguageDetection("und", script, "ambiguous_latin", None)
