"""Request and response models (Pydantic v2)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class LanguageInfo(BaseModel):
    code: str
    name: str
    native_name: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ErrorResponse(BaseModel):
    success: Literal[False] = False
    error: ErrorBody


# ----- Speech-to-text -----

class SttLanguage(LanguageInfo):
    # Speech in this language can be transcribed.
    stt: bool
    # Transcripts can be translated into this language.
    translate: bool


class SttLanguagesResponse(BaseModel):
    success: Literal[True] = True
    languages: list[SttLanguage]
    translation_engines: list[str]


class Segment(BaseModel):
    start: float
    end: float
    text: str


TranslationStatus = Literal["translated", "skipped_same_language", "not_requested", "unavailable"]


class TranscribeResponse(BaseModel):
    success: Literal[True] = True
    id: str
    filename: str
    original_transcription: str
    detected_source_language: LanguageInfo
    language_probability: float
    # True when the detection confidence is below the configured threshold.
    low_confidence: bool
    target_language: LanguageInfo | None
    translated_transcription: str | None
    translation_status: TranslationStatus
    # Explains why a requested translation was not produced.
    translation_message: str | None = None
    # The text to show: the translation when there is one, otherwise the original.
    final_text: str
    segments: list[Segment]
    audio_duration_seconds: float
    processing_duration_seconds: float
    timings_ms: dict[str, int]
    stt_model: str
    translation_model: str | None
    created_at: datetime


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    source_language: str = Field(min_length=2, max_length=10)
    target_language: str = Field(min_length=2, max_length=10)


class TranslateResponse(BaseModel):
    success: Literal[True] = True
    source_language: LanguageInfo
    target_language: LanguageInfo
    translated_text: str | None
    translation_status: TranslationStatus
    translation_message: str | None = None
    model: str | None
    processing_duration_seconds: float


# ----- Text-to-speech -----

class TtsVoice(BaseModel):
    id: str
    name: str
    gender: Literal["female", "male"]


class TtsLanguage(LanguageInfo):
    voices: list[TtsVoice]


class TtsLanguagesResponse(BaseModel):
    success: Literal[True] = True
    model: str
    languages: list[TtsLanguage]
    formats: list[str]
    max_characters: int


class TtsVoiceConfig(BaseModel):
    """Optional voice settings. Leave any field out to use the default."""

    voice: str | None = Field(default=None, description="Voice id from GET /api/tts/languages")
    speed: Literal["slow", "normal", "fast"] = "normal"


class TtsRequest(BaseModel):
    text: str = Field(min_length=1)
    language: str = Field(min_length=2, max_length=10)
    format: Literal["wav", "mp3"] | None = None
    voice: TtsVoiceConfig | None = None


class TtsResponse(BaseModel):
    success: Literal[True] = True
    id: str
    # Relative URL of the generated audio; add ?download=1 for a file download.
    audio_url: str
    audio_format: Literal["wav", "mp3"]
    mime_type: str
    language: LanguageInfo
    voice: TtsVoice | None
    speed: str
    text: str
    characters: int
    chunks: int
    sample_rate: int
    audio_duration_seconds: float
    processing_duration_seconds: float
    model: str
    created_at: datetime


# ----- System -----

class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    # False when something the server needs (FFmpeg) is missing.
    ready: bool
    version: str
    device: str
    compute_type: str
    ffmpeg: bool
    stt: dict[str, Any]
    translation: dict[str, Any]
    tts: dict[str, Any]
    limits: dict[str, Any]


class HistoryItem(BaseModel):
    id: str
    kind: Literal["stt", "tts"]
    created_at: datetime
    data: dict[str, Any]


class HistoryResponse(BaseModel):
    success: Literal[True] = True
    items: list[HistoryItem]
    total: int
    limit: int
    offset: int
