"""STTService: validate → preprocess → detect language → transcribe → translate."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.engines.recognizer import SpeechRecognizer
from app.languages import Language, normalize_code
from app.schemas import Segment, TranscribeResponse
from app.services.audio_service import AudioProcessingService
from app.services.language_service import LanguageService
from app.services.translation_service import TranslationService

logger = logging.getLogger(__name__)


class SttService:
    def __init__(
        self,
        settings: Settings,
        recognizer: SpeechRecognizer,
        audio: AudioProcessingService,
        translation: TranslationService,
        languages: LanguageService,
    ) -> None:
        self._settings = settings
        self._recognizer = recognizer
        self._audio = audio
        self._translation = translation
        self._languages = languages

    def transcribe_file(
        self, path: Path, *, filename: str, extension: str, target: Language | None
    ) -> TranscribeResponse:
        """Runs the whole pipeline on an uploaded file. Blocking; call it from a worker thread."""
        started = time.perf_counter()
        timings: dict[str, int] = {}
        mark = started

        def lap(name: str) -> None:
            nonlocal mark
            now = time.perf_counter()
            timings[name] = int((now - mark) * 1000)
            mark = now

        info = self._audio.inspect(path, extension)
        lap("validate")
        samples = self._audio.load_for_recognition(path, info)
        lap("preprocess")
        detection = self._recognizer.detect_language(samples)
        lap("detect_language")
        transcription = self._recognizer.transcribe(samples, detection.code)
        lap("transcribe")
        del samples

        source_code = normalize_code(detection.code)
        outcome = self._translation.translate(transcription.text, source_code, target)
        if outcome.status in ("translated", "unavailable") and target is not None:
            lap("translate")

        total = time.perf_counter() - started
        logger.info(
            "transcription finished",
            extra={
                "source_language": source_code,
                "target_language": target.code if target else None,
                "translation_status": outcome.status,
                "audio_seconds": round(info.duration_seconds, 2),
                "processing_seconds": round(total, 2),
                "real_time_factor": round(total / max(info.duration_seconds, 0.01), 3),
            },
        )
        return TranscribeResponse(
            id=uuid.uuid4().hex,
            filename=filename,
            original_transcription=transcription.text,
            detected_source_language=self._languages.info(source_code),
            language_probability=round(detection.probability, 4),
            low_confidence=detection.probability < self._settings.language_confidence_threshold,
            target_language=self._languages.info(target.code) if target else None,
            translated_transcription=outcome.text,
            translation_status=outcome.status,  # type: ignore[arg-type]
            translation_message=outcome.message,
            final_text=outcome.text if outcome.text is not None else transcription.text,
            segments=[Segment(start=round(s.start, 2), end=round(s.end, 2), text=s.text) for s in transcription.segments],
            audio_duration_seconds=round(info.duration_seconds, 2),
            processing_duration_seconds=round(total, 3),
            timings_ms=timings,
            stt_model=self._recognizer.model_name,
            translation_model=outcome.model,
            created_at=datetime.now(timezone.utc),
        )
