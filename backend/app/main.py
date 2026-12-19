"""FastAPI application: wiring, middleware and error handling."""

from __future__ import annotations

import logging
import time
import uuid
from collections import deque
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api import stt, system, tts
from app.config import Settings, get_settings
from app.container import build_services
from app.engines.recognizer import SpeechRecognizer
from app.engines.synthesizer import SpeechSynthesizer
from app.engines.translator import TranslationRouter
from app.errors import AppError
from app.logging_config import configure_logging, request_id_var

logger = logging.getLogger("app")


def error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "success": False,
        "error": {"code": code, "message": message, "details": details or {}, "request_id": request_id_var.get()},
    }


class _BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Refuses oversized uploads before they are read into memory or onto disk."""

    def __init__(self, app: ASGIApp, max_bytes: int, max_mb: int) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.max_mb = max_mb

    async def _reject(self, send: Send) -> None:
        response = JSONResponse(
            error_payload("FILE_TOO_LARGE", f"The upload is larger than the {self.max_mb} MB limit.",
                          {"max_upload_mb": self.max_mb}),
            status_code=413,
        )
        await send({"type": "http.response.start", "status": 413, "headers": response.raw_headers})
        await send({"type": "http.response.body", "body": response.body})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > self.max_bytes:
            await self._reject(send)
            return

        received = 0
        started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _BodyTooLarge
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if started:
                raise
            await self._reject(send)


class RateLimitMiddleware:
    """Per-client limit on POST requests (uploads and speech generation): N per minute, then 429.

    Counts live in this process, which is correct for the single worker the server runs with.
    Behind a proxy, start uvicorn with --proxy-headers so the client address is the visitor's.
    """

    WINDOW_SECONDS = 60.0

    def __init__(self, app: ASGIApp, per_minute: int) -> None:
        self.app = app
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = {}

    def _retry_after(self, client: str, now: float) -> int | None:
        """Records the request; returns seconds to wait when the client is over the limit."""
        if len(self._hits) > 10_000:
            self._hits = {key: hits for key, hits in self._hits.items() if hits and now - hits[-1] < self.WINDOW_SECONDS}
        hits = self._hits.setdefault(client, deque())
        while hits and now - hits[0] >= self.WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= self.per_minute:
            return max(1, int(self.WINDOW_SECONDS - (now - hits[0])) + 1)
        hits.append(now)
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST" or self.per_minute <= 0:
            await self.app(scope, receive, send)
            return
        client = (scope.get("client") or ("unknown", 0))[0]
        wait = self._retry_after(client, time.monotonic())
        if wait is None:
            await self.app(scope, receive, send)
            return
        response = JSONResponse(
            error_payload("RATE_LIMITED", f"Too many requests. Try again in {wait} seconds.",
                          {"limit_per_minute": self.per_minute, "retry_after_seconds": wait}),
            status_code=429,
            headers={"Retry-After": str(wait)},
        )
        await send({"type": "http.response.start", "status": 429, "headers": response.raw_headers})
        await send({"type": "http.response.body", "body": response.body})


def init_error_monitoring(settings: Settings) -> bool:
    """Turns on Sentry error reporting when SENTRY_DSN is set. Returns whether it is on."""
    if not settings.sentry_dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logger.error("SENTRY_DSN is set but sentry-sdk is not installed; errors are only logged")
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        release=settings.app_version,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        send_default_pii=False,
    )
    return True


def create_app(
    settings: Settings | None = None,
    *,
    recognizer: SpeechRecognizer | None = None,
    translation: TranslationRouter | None = None,
    synthesizer: SpeechSynthesizer | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    monitoring = init_error_monitoring(settings)
    services = build_services(settings, recognizer=recognizer, translation=translation, synthesizer=synthesizer)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "starting",
            extra={
                "device": services.runtime.device, "compute_type": services.runtime.compute_type,
                "stt_model": services.runtime.stt_model, "translation_engines": services.translation.engine_names,
                "tts_model": services.synthesizer.model_name, "ffmpeg": services.ffmpeg_available,
                "error_monitoring": monitoring, "rate_limit_per_minute": settings.rate_limit_per_minute,
            },
        )
        if not services.ffmpeg_available:
            logger.error("FFmpeg/ffprobe not found: audio cannot be processed until it is installed")
        removed = services.tts.cleanup_expired()
        if removed:
            logger.info("removed expired audio files", extra={"count": removed})
        if settings.warmup_models:
            await run_in_threadpool(services.recognizer.load)
            try:
                await run_in_threadpool(services.synthesizer.load)
            except AppError as exc:
                logger.error("TTS model warm-up failed", extra={"error": exc.message})
        yield
        logger.info("stopped")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Multilingual speech-to-text, translation and text-to-speech.",
        lifespan=lifespan,
    )
    app.state.services = services

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request",
            extra={
                "request_id": request_id, "method": request.method, "path": request.url.path,
                "status": response.status_code, "duration_ms": int((time.perf_counter() - started) * 1000),
            },
        )
        return response

    # Multipart framing adds a little to the file size, so allow 1 MB on top of the limit.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_upload_bytes + 1024 * 1024,
                       max_mb=settings.max_upload_mb)
    app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute)
    # Added last, so it is outermost and error responses carry CORS headers too.
    origins = settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        log = logger.error if exc.status_code >= 500 else logger.info
        log("request failed", extra={"error_code": exc.code, "error": exc.message})
        return JSONResponse(error_payload(exc.code, exc.message, exc.details), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        first = errors[0] if errors else {}
        field = ".".join(str(part) for part in first.get("loc", [])[1:]) or "request"
        message = f"Invalid value for {field}: {first.get('msg', 'invalid request')}"
        details = {"errors": [{"field": ".".join(map(str, e.get("loc", [])[1:])), "message": e.get("msg")} for e in errors]}
        return JSONResponse(error_payload("VALIDATION_ERROR", message, details), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, f"HTTP_{exc.status_code}")
        return JSONResponse(error_payload(code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error")
        if monitoring:
            import sentry_sdk

            sentry_sdk.capture_exception(exc)
        return JSONResponse(
            error_payload("INTERNAL_ERROR", "The server ran into an unexpected problem."), status_code=500
        )

    app.include_router(system.router)
    app.include_router(stt.router)
    app.include_router(stt.translate_router)
    app.include_router(tts.router)
    return app


app = create_app()
