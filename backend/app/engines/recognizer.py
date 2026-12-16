"""Speech recognition and spoken-language detection with Faster-Whisper."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

from app.config import Settings
from app.device import RuntimeInfo
from app.errors import ModelUnavailableError, NoSpeechDetectedError
from app.model_registry import ModelRegistry

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class LanguageDetection:
    code: str
    probability: float
    # Next most likely languages, best first.
    alternatives: list[tuple[str, float]] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass(frozen=True, slots=True)
class Transcription:
    text: str
    segments: list[TranscriptSegment]


class SpeechRecognizer(Protocol):
    """What the STT pipeline needs from a recognition engine."""

    model_name: str

    @property
    def loaded(self) -> bool: ...
    def load(self) -> None: ...
    def supported_languages(self) -> set[str]: ...
    def detect_language(self, audio: np.ndarray) -> LanguageDetection: ...
    def transcribe(self, audio: np.ndarray, language: str) -> Transcription: ...


class FasterWhisperRecognizer:
    """One Whisper model per process, shared by all requests (CTranslate2 is thread-safe)."""

    def __init__(self, settings: Settings, runtime: RuntimeInfo, registry: ModelRegistry) -> None:
        self._settings = settings
        self._runtime = runtime
        self._registry = registry
        self.model_name = runtime.stt_model
        self._key = f"whisper:{runtime.stt_model}:{runtime.device}:{runtime.compute_type}"

    @property
    def loaded(self) -> bool:
        return self._registry.is_loaded(self._key)

    def _create(self) -> Any:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ModelUnavailableError(
                "faster-whisper is not installed on the server. Run: pip install -r requirements.txt"
            ) from exc
        try:
            return WhisperModel(
                self._runtime.stt_model,
                device=self._runtime.device,
                compute_type=self._runtime.compute_type,
                cpu_threads=self._settings.stt_cpu_threads,
                num_workers=self._settings.max_concurrent_jobs,
            )
        except Exception as exc:  # noqa: BLE001 - download, memory and CUDA errors all end here
            logger.exception("could not load the Whisper model")
            raise ModelUnavailableError(
                f'The speech recognition model "{self._runtime.stt_model}" could not be loaded: {exc}',
                details={"model": self._runtime.stt_model, "device": self._runtime.device},
            ) from exc

    def _model(self) -> Any:
        return self._registry.get_or_load(self._key, self._create)

    def load(self) -> None:
        self._model()

    def supported_languages(self) -> set[str]:
        try:
            from faster_whisper.tokenizer import _LANGUAGE_CODES

            return set(_LANGUAGE_CODES)
        except ImportError:
            return set()

    def detect_language(self, audio: np.ndarray) -> LanguageDetection:
        """Detects the spoken language from several speech windows (silence is skipped by VAD)."""
        model = self._model()
        try:
            code, probability, ranked = model.detect_language(
                audio,
                vad_filter=self._settings.stt_vad_filter,
                language_detection_segments=self._settings.language_detection_segments,
                language_detection_threshold=self._settings.language_confidence_threshold,
            )
        except (ValueError, IndexError) as exc:
            # Raised when voice-activity detection leaves nothing to analyse.
            raise NoSpeechDetectedError("No speech was found in this recording.") from exc
        if not code:
            raise NoSpeechDetectedError("No speech was found in this recording.")
        alternatives = [(str(lang), float(prob)) for lang, prob in list(ranked)[:5] if lang != code]
        return LanguageDetection(code=str(code), probability=float(probability), alternatives=alternatives)

    def transcribe(self, audio: np.ndarray, language: str) -> Transcription:
        """Transcribes in the given (detected) language. Whisper's own translate task is not used."""
        model = self._model()
        segments_iter, _info = model.transcribe(
            audio,
            language=language,
            task="transcribe",
            beam_size=self._settings.stt_beam_size,
            vad_filter=self._settings.stt_vad_filter,
            vad_parameters={"min_silence_duration_ms": 500},
            # Each window is decoded on its own, so one bad window cannot derail the rest.
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
        )
        segments: list[TranscriptSegment] = []
        for segment in segments_iter:
            text = segment.text.strip()
            # Typical signature of text invented over silence or music.
            hallucinated = segment.no_speech_prob > 0.6 and segment.avg_logprob < -1.0
            if text and not hallucinated:
                segments.append(TranscriptSegment(float(segment.start), float(segment.end), text))
        if not segments:
            raise NoSpeechDetectedError("No speech was found in this recording.")
        return Transcription(text=" ".join(s.text for s in segments), segments=segments)
