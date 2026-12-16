"""Speech-to-text endpoints."""

from __future__ import annotations

import logging
import tempfile
import time
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse

from app.container import Services, get_services
from app.errors import FileTooLargeError, InvalidAudioError, NotFoundError, UnsupportedLanguageError
from app.languages import get_language, normalize_code
from app.schemas import SttLanguagesResponse, TranscribeResponse, TranslateRequest, TranslateResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/stt", tags=["Speech-to-Text"])
translate_router = APIRouter(prefix="/api", tags=["Translation"])

_CHUNK = 1024 * 1024


async def _save_upload(upload: UploadFile, extension: str, services: Services) -> Path:
    """Streams the upload to a temporary file, enforcing the size limit as it goes."""
    temp_dir = services.settings.temp_dir
    if temp_dir is not None:
        temp_dir.mkdir(parents=True, exist_ok=True)
    limit = services.settings.max_upload_bytes
    written = 0
    handle = tempfile.NamedTemporaryFile(
        prefix="stt-", suffix=f".{extension}", dir=temp_dir, delete=False
    )
    path = Path(handle.name)
    try:
        with handle:
            while chunk := await upload.read(_CHUNK):
                written += len(chunk)
                if written > limit:
                    raise FileTooLargeError(
                        f"The file is larger than the {services.settings.max_upload_mb} MB limit.",
                        details={"max_upload_mb": services.settings.max_upload_mb},
                    )
                handle.write(chunk)
        if written == 0:
            raise InvalidAudioError("The uploaded file is empty.")
        return path
    except BaseException:
        path.unlink(missing_ok=True)
        raise


@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    summary="Transcribe an audio file and optionally translate the transcript",
)
async def transcribe(
    file: UploadFile = File(..., description="MP3, WAV, M4A, AAC or OGG audio"),
    target_language: str | None = Form(
        default=None, description="Output language code, e.g. 'en'. Leave empty to keep the spoken language."
    ),
    services: Services = Depends(get_services),
) -> TranscribeResponse:
    filename = Path(file.filename or "audio").name
    # Cheap checks first, so bad requests never take a job slot or touch a model.
    extension = services.audio.validate_filename(filename)
    target = services.languages.resolve_translation_target(target_language)

    path = await _save_upload(file, extension, services)
    try:
        async with services.stt_limiter.slot():
            result = await run_in_threadpool(
                services.stt.transcribe_file, path, filename=filename, extension=extension, target=target
            )
    finally:
        # The upload is only needed while it is processed.
        path.unlink(missing_ok=True)
        await file.close()

    if services.history is not None:
        await run_in_threadpool(
            services.history.add, result.id, "stt", result.created_at.isoformat(), result.model_dump(mode="json")
        )
    return result


@router.get("/languages", response_model=SttLanguagesResponse, summary="Languages the STT pipeline supports")
async def stt_languages(services: Services = Depends(get_services)) -> SttLanguagesResponse:
    return SttLanguagesResponse(
        languages=services.languages.stt_languages(),
        translation_engines=services.translation.engine_names,
    )


@router.get(
    "/transcriptions/{transcription_id}/download",
    response_class=PlainTextResponse,
    summary="Download a saved transcript as a text file",
)
async def download_transcription(
    transcription_id: str,
    variant: Literal["final", "original", "translated"] = Query(default="final"),
    services: Services = Depends(get_services),
) -> PlainTextResponse:
    item = None
    if services.history is not None:
        item = await run_in_threadpool(services.history.get, transcription_id)
    if item is None or item["kind"] != "stt":
        raise NotFoundError("This transcription does not exist.")
    data = item["data"]
    text = {
        "final": data.get("final_text"),
        "original": data.get("original_transcription"),
        "translated": data.get("translated_transcription"),
    }[variant]
    if not text:
        raise NotFoundError("This transcription has no translated text.")
    return PlainTextResponse(
        text,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="transcription-{transcription_id[:8]}-{variant}.txt"'},
    )


@translate_router.post("/translate", response_model=TranslateResponse, summary="Translate text on its own")
async def translate_text(request: TranslateRequest, services: Services = Depends(get_services)) -> TranslateResponse:
    started = time.perf_counter()
    source = get_language(request.source_language)
    if source is None:
        raise UnsupportedLanguageError(
            f'The source language "{request.source_language}" is not supported.',
            details={"source_language": request.source_language},
        )
    target = services.languages.resolve_translation_target(request.target_language)
    if target is None:
        raise UnsupportedLanguageError("Choose a target language.", details={"target_language": request.target_language})
    # Translation shares the transcription limiter: both use the same translation model.
    async with services.stt_limiter.slot():
        outcome = await run_in_threadpool(
            services.translation.translate, request.text.strip(), normalize_code(source.code), target
        )
    return TranslateResponse(
        source_language=services.languages.info(source.code),
        target_language=services.languages.info(target.code),
        translated_text=outcome.text,
        translation_status=outcome.status,  # type: ignore[arg-type]
        translation_message=outcome.message,
        model=outcome.model,
        processing_duration_seconds=round(time.perf_counter() - started, 3),
    )
