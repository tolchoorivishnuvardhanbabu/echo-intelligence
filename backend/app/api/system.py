"""Health and history endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from fastapi.concurrency import run_in_threadpool

from app.audio.validation import ALLOWED_EXTENSIONS
from app.container import Services, get_services
from app.errors import NotFoundError
from app.schemas import HealthResponse, HistoryItem, HistoryResponse

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health", response_model=HealthResponse, summary="Server status, models and limits")
async def health(services: Services = Depends(get_services)) -> HealthResponse:
    settings, runtime = services.settings, services.runtime
    return HealthResponse(
        ready=services.ffmpeg_available,
        version=settings.app_version,
        device=runtime.device,
        compute_type=runtime.compute_type,
        ffmpeg=services.ffmpeg_available,
        stt={
            "engine": "faster-whisper",
            "model": services.recognizer.model_name,
            "loaded": services.recognizer.loaded,
        },
        translation={
            "engines": services.translation.engine_names,
            "loaded": services.translation.loaded,
        },
        tts={
            "model": services.synthesizer.model_name,
            "loaded": services.synthesizer.loaded,
            "device": services.synthesizer.device,
        },
        limits={
            "max_upload_mb": settings.max_upload_mb,
            "max_audio_minutes": settings.max_audio_minutes,
            "max_tts_characters": settings.max_tts_characters,
            "audio_formats": list(ALLOWED_EXTENSIONS),
        },
    )


@router.get("/history", response_model=HistoryResponse, summary="Past transcriptions and generated speech")
async def list_history(
    kind: Literal["stt", "tts"] | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    services: Services = Depends(get_services),
) -> HistoryResponse:
    if services.history is None:
        return HistoryResponse(items=[], total=0, limit=limit, offset=offset)
    rows, total = await run_in_threadpool(services.history.list, kind, limit, offset)
    return HistoryResponse(items=[HistoryItem(**row) for row in rows], total=total, limit=limit, offset=offset)


@router.delete("/history/{item_id}", status_code=204, summary="Delete a history entry and its audio")
async def delete_history(item_id: str, services: Services = Depends(get_services)) -> Response:
    deleted = False
    if services.history is not None:
        deleted = await run_in_threadpool(services.history.delete, item_id)
    if not deleted:
        raise NotFoundError("This history entry does not exist.")
    if item_id.isalnum():
        services.tts.delete_audio(item_id)
    return Response(status_code=204)
