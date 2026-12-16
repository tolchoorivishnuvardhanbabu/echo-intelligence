"""Text-to-speech endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.audio.postprocess import MIME_TYPES
from app.container import Services, get_services
from app.schemas import TtsLanguagesResponse, TtsRequest, TtsResponse

router = APIRouter(prefix="/api/tts", tags=["Text-to-Speech"])


@router.post("/generate", response_model=TtsResponse, summary="Generate speech from text")
async def generate(request: TtsRequest, services: Services = Depends(get_services)) -> TtsResponse:
    # Validation is cheap and runs before the request waits for a generation slot.
    text, language, voice = services.tts.prepare(request)
    async with services.tts_limiter.slot():
        result = await run_in_threadpool(services.tts.generate, request, text, language, voice)
    if services.history is not None:
        await run_in_threadpool(
            services.history.add, result.id, "tts", result.created_at.isoformat(), result.model_dump(mode="json")
        )
    return result


@router.get("/languages", response_model=TtsLanguagesResponse, summary="Languages and voices the TTS model supports")
async def tts_languages(services: Services = Depends(get_services)) -> TtsLanguagesResponse:
    return TtsLanguagesResponse(
        model=services.synthesizer.model_name,
        languages=services.languages.tts_languages(),
        formats=["mp3", "wav"],
        max_characters=services.settings.max_tts_characters,
    )


@router.get("/audio/{name}", summary="Play or download generated audio", response_class=FileResponse)
async def audio(
    name: str,
    download: bool = Query(default=False, description="Send as a file download instead of inline"),
    services: Services = Depends(get_services),
) -> FileResponse:
    path = services.tts.audio_path(name)
    extension = path.suffix.lstrip(".")
    # FileResponse supports Range requests, so the browser player can seek.
    return FileResponse(
        path,
        media_type=MIME_TYPES[extension],
        filename=f"speech-{path.stem[:8]}.{extension}" if download else None,
        content_disposition_type="attachment" if download else "inline",
    )
