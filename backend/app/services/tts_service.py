"""TTSService: validate → preprocess text → synthesize → post-process → encode → store."""

from __future__ import annotations

import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.engines.synthesizer import SpeechSynthesizer, Voice
from app.engines.tts_text import chunk_text, has_speakable_content, normalize_tts_text
from app.errors import AppError, NotFoundError
from app.languages import Language
from app.schemas import TtsRequest, TtsResponse, TtsVoice
from app.services.audio_service import AudioProcessingService
from app.services.language_service import LanguageService

logger = logging.getLogger(__name__)

SENTENCE_PAUSE_MS = 250
PARAGRAPH_PAUSE_MS = 550
_AUDIO_NAME = re.compile(r"^[0-9a-f]{32}\.(wav|mp3)$")


class InvalidTextError(AppError):
    code = "INVALID_TEXT"
    status_code = 422


class TextTooLongError(AppError):
    code = "TEXT_TOO_LONG"
    status_code = 422


class UnsupportedVoiceError(AppError):
    code = "UNSUPPORTED_VOICE"
    status_code = 422


class TtsService:
    def __init__(
        self,
        settings: Settings,
        synthesizer: SpeechSynthesizer,
        audio: AudioProcessingService,
        languages: LanguageService,
    ) -> None:
        self._settings = settings
        self._synthesizer = synthesizer
        self._audio = audio
        self._languages = languages
        self._output_dir = settings.tts_output_dir

    # ----- validation -----

    def prepare(self, request: TtsRequest) -> tuple[str, Language, Voice | None]:
        """Validates text, language and voice. Cheap, so it runs before a job slot is taken."""
        text = normalize_tts_text(request.text)
        if not text or not has_speakable_content(text):
            raise InvalidTextError("Enter some text to convert to speech.")
        limit = self._settings.max_tts_characters
        if len(text) > limit:
            raise TextTooLongError(
                f"The text has {len(text):,} characters; the limit is {limit:,}.",
                details={"characters": len(text), "max_characters": limit},
            )
        language, voices = self._languages.resolve_speech_language(request.language)
        voice: Voice | None = voices[0] if voices else None
        wanted = (request.voice.voice or "").strip().lower() if request.voice else ""
        if wanted:
            voice = next((v for v in voices if v.id == wanted), None)
            if voice is None:
                raise UnsupportedVoiceError(
                    f'The voice "{wanted}" is not available for this language.',
                    details={"voice": wanted, "available": [v.id for v in voices]},
                )
        return text, language, voice

    # ----- generation -----

    def generate(self, request: TtsRequest, text: str, language: Language, voice: Voice | None) -> TtsResponse:
        """Runs synthesis and writes the audio file. Blocking; call it from a worker thread."""
        started = time.perf_counter()
        audio_format = request.format or self._settings.tts_default_format
        speed = request.voice.speed if request.voice else "normal"
        chunks = chunk_text(text, self._settings.tts_chunk_characters)

        pieces = []
        pauses: list[int] = []
        sample_rate = 0
        for index, chunk in enumerate(chunks):
            samples, sample_rate = self._synthesizer.synthesize(chunk.text, language.code, voice, speed)
            trimmed = self._audio.trim(samples, sample_rate)
            if trimmed.size == 0:
                logger.warning("a chunk produced only silence", extra={"chunk_index": index})
                continue
            pieces.append(trimmed)
            pauses.append(PARAGRAPH_PAUSE_MS if chunk.ends_paragraph else SENTENCE_PAUSE_MS)
        if not pieces:
            raise InvalidTextError(
                "No speech could be produced from this text. Write it in the script of the selected "
                "language, and spell numbers out as words."
            )

        audio = self._audio.assemble(pieces, pauses, sample_rate)
        del pieces
        encoded = self._audio.encode(audio, sample_rate, audio_format)

        item_id = uuid.uuid4().hex
        self._write(f"{item_id}.{audio_format}", encoded)
        self.cleanup_expired()

        total = time.perf_counter() - started
        duration = audio.size / sample_rate
        logger.info(
            "speech generated",
            extra={
                "language": language.code, "voice": voice.id if voice else None, "characters": len(text),
                "chunks": len(chunks), "audio_seconds": round(duration, 2), "processing_seconds": round(total, 2),
            },
        )
        return TtsResponse(
            id=item_id,
            audio_url=f"/api/tts/audio/{item_id}.{audio_format}",
            audio_format=audio_format,
            mime_type=self._audio.mime_type(audio_format),
            language=self._languages.info(language.code),
            voice=TtsVoice(id=voice.id, name=voice.name, gender=voice.gender) if voice else None,
            speed=speed,
            text=text,
            characters=len(text),
            chunks=len(chunks),
            sample_rate=sample_rate,
            audio_duration_seconds=round(duration, 2),
            processing_duration_seconds=round(total, 3),
            model=self._synthesizer.model_name,
            created_at=datetime.now(timezone.utc),
        )

    # ----- files -----

    def _write(self, name: str, data: bytes) -> None:
        """Writes to a temporary name first so a half-written file is never served."""
        self._output_dir.mkdir(parents=True, exist_ok=True)
        temporary = self._output_dir / f".{name}.part"
        try:
            temporary.write_bytes(data)
            os.replace(temporary, self._output_dir / name)
        finally:
            temporary.unlink(missing_ok=True)

    def audio_path(self, name: str) -> Path:
        """Resolves a generated file by name; the strict pattern rules out path tricks."""
        if not _AUDIO_NAME.match(name):
            raise NotFoundError("This audio file does not exist.")
        path = self._output_dir / name
        if not path.is_file():
            raise NotFoundError("This audio file has expired or was deleted. Generate it again.")
        return path

    def delete_audio(self, item_id: str) -> None:
        for ext in ("wav", "mp3"):
            (self._output_dir / f"{item_id}.{ext}").unlink(missing_ok=True)

    def cleanup_expired(self) -> int:
        """Deletes generated files older than the retention period, and stale partial files."""
        if not self._output_dir.is_dir():
            return 0
        cutoff = time.time() - self._settings.tts_retention_hours * 3600
        removed = 0
        for path in self._output_dir.iterdir():
            try:
                if path.is_file() and path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed += 1
            except OSError:
                logger.warning("could not remove an expired audio file", extra={"file": path.name})
        return removed
