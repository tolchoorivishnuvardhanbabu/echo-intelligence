"""Domain errors. Each one maps to an HTTP status and a stable error code."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    code = "INTERNAL_ERROR"
    status_code = 500

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class UnsupportedAudioFormatError(AppError):
    code = "UNSUPPORTED_AUDIO_FORMAT"
    status_code = 415


class InvalidAudioError(AppError):
    code = "INVALID_AUDIO"
    status_code = 422


class FileTooLargeError(AppError):
    code = "FILE_TOO_LARGE"
    status_code = 413


class AudioTooLongError(AppError):
    code = "AUDIO_TOO_LONG"
    status_code = 422


class NoSpeechDetectedError(AppError):
    code = "NO_SPEECH_DETECTED"
    status_code = 422


class UnsupportedLanguageError(AppError):
    code = "UNSUPPORTED_LANGUAGE"
    status_code = 422


class ModelUnavailableError(AppError):
    code = "MODEL_UNAVAILABLE"
    status_code = 503


class ServerBusyError(AppError):
    code = "QUEUE_FULL"
    status_code = 429


class DependencyMissingError(AppError):
    code = "DEPENDENCY_MISSING"
    status_code = 503


class NotFoundError(AppError):
    code = "NOT_FOUND"
    status_code = 404
