"""LanguageService: what each module can do in each language, from the engines actually loaded."""

from __future__ import annotations

from app.engines.recognizer import SpeechRecognizer
from app.engines.synthesizer import SpeechSynthesizer, Voice
from app.errors import UnsupportedLanguageError
from app.languages import Language, all_languages, get_language, normalize_code
from app.schemas import LanguageInfo, SttLanguage, TtsLanguage, TtsVoice
from app.services.translation_service import TranslationService


class LanguageService:
    def __init__(
        self, recognizer: SpeechRecognizer, translation: TranslationService, synthesizer: SpeechSynthesizer
    ) -> None:
        self._recognizer = recognizer
        self._translation = translation
        self._synthesizer = synthesizer

    @staticmethod
    def info(code: str) -> LanguageInfo:
        language = get_language(code)
        if language is None:
            # Whisper can detect languages outside the registry; report the bare code.
            return LanguageInfo(code=code, name=code.upper(), native_name=code.upper())
        return LanguageInfo(code=language.code, name=language.name, native_name=language.native_name)

    def stt_languages(self) -> list[SttLanguage]:
        recognizable = self._recognizer.supported_languages()
        translatable = self._translation.target_codes()
        result: list[SttLanguage] = []
        for language in all_languages():
            # Without the engine's own list, fall back to the registry's flag.
            stt = language.code in recognizable if recognizable else language.whisper
            translate = language.code in translatable
            if stt or translate:
                result.append(
                    SttLanguage(code=language.code, name=language.name, native_name=language.native_name,
                                stt=stt, translate=translate)
                )
        return result

    def tts_languages(self) -> list[TtsLanguage]:
        result: list[TtsLanguage] = []
        for code, voices in self._synthesizer.languages().items():
            language = get_language(code)
            if language is not None:
                result.append(
                    TtsLanguage(
                        code=language.code, name=language.name, native_name=language.native_name,
                        voices=[TtsVoice(id=v.id, name=v.name, gender=v.gender) for v in voices],
                    )
                )
        return result

    def resolve_translation_target(self, requested: str | None) -> Language | None:
        """The output language for a transcript; None keeps the spoken language."""
        code = normalize_code(requested)
        if code in ("", "auto", "none", "original"):
            return None
        language = get_language(code)
        supported = self._translation.target_codes()
        if language is None or code not in supported:
            raise UnsupportedLanguageError(
                f'The output language "{requested}" is not supported.',
                details={"target_language": requested, "supported": sorted(supported)},
            )
        return language

    def resolve_speech_language(self, requested: str) -> tuple[Language, tuple[Voice, ...]]:
        """The language to speak in, with its voices; refuses languages the model cannot speak."""
        code = normalize_code(requested)
        supported = self._synthesizer.languages()
        language = get_language(code)
        if language is None or code not in supported:
            raise UnsupportedLanguageError(
                f'Speech cannot be generated in "{requested}" with the installed model.',
                details={"language": requested, "supported": sorted(supported)},
            )
        return language, supported[code]
