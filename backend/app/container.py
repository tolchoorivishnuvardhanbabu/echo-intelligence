"""Everything a request handler needs, built once per process."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

from fastapi import Request

from app.config import Settings
from app.device import RuntimeInfo, resolve_runtime
from app.engines.recognizer import FasterWhisperRecognizer, SpeechRecognizer
from app.engines.synthesizer import SpeechSynthesizer, build_synthesizer
from app.engines.translator import TranslationRouter, build_translation_router
from app.errors import ServerBusyError
from app.model_registry import ModelRegistry
from app.services.audio_service import AudioProcessingService
from app.services.history import HistoryStore
from app.services.language_service import LanguageService
from app.services.stt_service import SttService
from app.services.translation_service import TranslationService
from app.services.tts_service import TtsService


class JobLimiter:
    """Bounds heavy work: a few jobs run, a few wait, the rest are refused with 429."""

    def __init__(self, max_concurrent: int, max_queued: int, what: str) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._max_concurrent = max_concurrent
        self._max_queued = max_queued
        self._active = 0
        self._waiting = 0
        self._what = what

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        if self._active >= self._max_concurrent and self._waiting >= self._max_queued:
            raise ServerBusyError(f"The server is busy with other {self._what} requests. Try again in a moment.")
        self._waiting += 1
        try:
            await self._semaphore.acquire()
        finally:
            self._waiting -= 1
        self._active += 1
        try:
            yield
        finally:
            self._active -= 1
            self._semaphore.release()


@dataclass(slots=True)
class Services:
    settings: Settings
    runtime: RuntimeInfo
    registry: ModelRegistry
    recognizer: SpeechRecognizer
    synthesizer: SpeechSynthesizer
    audio: AudioProcessingService
    translation: TranslationService
    languages: LanguageService
    stt: SttService
    tts: TtsService
    history: HistoryStore | None
    stt_limiter: JobLimiter
    tts_limiter: JobLimiter
    ffmpeg_available: bool


def build_services(
    settings: Settings,
    *,
    recognizer: SpeechRecognizer | None = None,
    translation: TranslationRouter | None = None,
    synthesizer: SpeechSynthesizer | None = None,
) -> Services:
    """Wires the application. Tests pass their own engines; production builds the real ones."""
    registry = ModelRegistry()
    runtime = resolve_runtime(settings.stt_model, settings.stt_device, settings.stt_compute_type)
    recognizer = recognizer or FasterWhisperRecognizer(settings, runtime, registry)
    synthesizer = synthesizer or build_synthesizer(settings, registry)
    router = translation if translation is not None else build_translation_router(settings, registry)

    audio = AudioProcessingService(settings)
    translation_service = TranslationService(router)
    languages = LanguageService(recognizer, translation_service, synthesizer)
    return Services(
        settings=settings,
        runtime=runtime,
        registry=registry,
        recognizer=recognizer,
        synthesizer=synthesizer,
        audio=audio,
        translation=translation_service,
        languages=languages,
        stt=SttService(settings, recognizer, audio, translation_service, languages),
        tts=TtsService(settings, synthesizer, audio, languages),
        history=HistoryStore(settings.database_path) if settings.history_enabled else None,
        # Separate limiters: a long transcription never blocks speech generation, and vice versa.
        stt_limiter=JobLimiter(settings.max_concurrent_jobs, settings.max_queued_jobs, "transcription"),
        tts_limiter=JobLimiter(settings.tts_max_concurrent_jobs, settings.tts_max_queued_jobs, "speech"),
        ffmpeg_available=audio.ffmpeg_available,
    )


def get_services(request: Request) -> Services:
    return request.app.state.services
