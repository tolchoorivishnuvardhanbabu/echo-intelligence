"""Central language registry.

Every language uses its ISO 639-1 code inside the system. This module maps that code to
what each model expects (Whisper and M2M-100 use the ISO code; IndicTrans2 and NLLB-200
use the FLORES-200 code).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Language:
    code: str
    name: str
    native_name: str
    # FLORES-200 code, used by NLLB-200 and IndicTrans2.
    flores: str
    # Faster-Whisper can transcribe this language.
    whisper: bool = True
    # Covered by IndicTrans2 (English and the scheduled Indian languages).
    indic: bool = False
    # Covered by M2M-100.
    m2m100: bool = True


_LANGUAGES: tuple[Language, ...] = (
    Language("en", "English", "English", "eng_Latn", indic=True),
    Language("hi", "Hindi", "हिन्दी", "hin_Deva", indic=True),
    Language("te", "Telugu", "తెలుగు", "tel_Telu", indic=True, m2m100=False),
    Language("ta", "Tamil", "தமிழ்", "tam_Taml", indic=True),
    Language("kn", "Kannada", "ಕನ್ನಡ", "kan_Knda", indic=True),
    Language("ml", "Malayalam", "മലയാളം", "mal_Mlym", indic=True),
    Language("bn", "Bengali", "বাংলা", "ben_Beng", indic=True),
    Language("mr", "Marathi", "मराठी", "mar_Deva", indic=True),
    Language("gu", "Gujarati", "ગુજરાતી", "guj_Gujr", indic=True),
    Language("pa", "Punjabi", "ਪੰਜਾਬੀ", "pan_Guru", indic=True),
    # Whisper has no Odia support, so Odia is a translation target only.
    Language("or", "Odia", "ଓଡ଼ିଆ", "ory_Orya", whisper=False, indic=True),
    Language("as", "Assamese", "অসমীয়া", "asm_Beng", indic=True, m2m100=False),
    Language("ur", "Urdu", "اردو", "urd_Arab", indic=True),
    Language("ne", "Nepali", "नेपाली", "npi_Deva", indic=True),
    Language("sa", "Sanskrit", "संस्कृतम्", "san_Deva", indic=True, m2m100=False),
    Language("sd", "Sindhi", "سنڌي", "snd_Arab", indic=True),
    Language("es", "Spanish", "Español", "spa_Latn"),
    Language("fr", "French", "Français", "fra_Latn"),
    Language("de", "German", "Deutsch", "deu_Latn"),
    Language("it", "Italian", "Italiano", "ita_Latn"),
    Language("pt", "Portuguese", "Português", "por_Latn"),
    Language("nl", "Dutch", "Nederlands", "nld_Latn"),
    Language("ru", "Russian", "Русский", "rus_Cyrl"),
    Language("ar", "Arabic", "العربية", "arb_Arab"),
    Language("fa", "Persian", "فارسی", "pes_Arab"),
    Language("he", "Hebrew", "עברית", "heb_Hebr"),
    Language("tr", "Turkish", "Türkçe", "tur_Latn"),
    Language("zh", "Chinese", "中文", "zho_Hans"),
    Language("ja", "Japanese", "日本語", "jpn_Jpan"),
    Language("ko", "Korean", "한국어", "kor_Hang"),
    Language("vi", "Vietnamese", "Tiếng Việt", "vie_Latn"),
    Language("id", "Indonesian", "Bahasa Indonesia", "ind_Latn"),
)

LANGUAGES: dict[str, Language] = {language.code: language for language in _LANGUAGES}


def normalize_code(code: str | None) -> str:
    """'EN', 'en-US' and ' en ' all become 'en'."""
    if not code:
        return ""
    return code.strip().lower().replace("_", "-").split("-")[0]


def get_language(code: str | None) -> Language | None:
    return LANGUAGES.get(normalize_code(code))


def all_languages() -> tuple[Language, ...]:
    return _LANGUAGES
