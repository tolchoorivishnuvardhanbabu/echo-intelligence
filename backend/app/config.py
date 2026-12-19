"""Application settings, read from environment variables or a local .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Speech Intelligence API"
    app_version: str = "1.0.0"
    log_level: str = "INFO"
    log_json: bool = True
    # Comma-separated list of allowed browser origins; "*" allows any.
    cors_origins: str = "*"

    # --- Speech recognition (Faster-Whisper) ---
    # "auto" picks a size from the available GPU/CPU memory; or tiny, base, small, medium,
    # large-v3, large-v3-turbo.
    stt_model: str = "auto"
    stt_device: Literal["auto", "cpu", "cuda"] = "auto"
    # "auto" = float16 on GPU, int8 on CPU. Others: int8_float16, float32, int16 ...
    stt_compute_type: str = "auto"
    stt_beam_size: int = Field(default=5, ge=1, le=10)
    stt_vad_filter: bool = True
    # 0 lets CTranslate2 decide.
    stt_cpu_threads: int = Field(default=0, ge=0)
    language_detection_segments: int = Field(default=3, ge=1, le=10)
    # Below this probability the detected language is flagged as uncertain.
    language_confidence_threshold: float = Field(default=0.6, ge=0.0, le=1.0)

    # --- Audio ---
    max_upload_mb: int = Field(default=100, ge=1)
    max_audio_minutes: float = Field(default=30.0, gt=0)
    audio_normalize: bool = True
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"
    # Where uploads are kept while they are processed; defaults to the system temp folder.
    temp_dir: Path | None = None

    # --- Translation ---
    # nllb: NLLB-200 for every pair. One open model, 200 languages. Licence CC-BY-NC 4.0
    #       (research / non-commercial use only).
    # commercial: IndicTrans2 for English/Indian-language pairs, M2M-100 for the rest (both MIT).
    # indictrans2: IndicTrans2 only.   m2m100: M2M-100 only.   none: no translation.
    translation_engine: Literal["nllb", "commercial", "indictrans2", "m2m100", "none"] = "nllb"
    translation_device: Literal["auto", "cpu", "cuda"] = "auto"
    indictrans2_en_indic_model: str = "ai4bharat/indictrans2-en-indic-dist-200M"
    indictrans2_indic_en_model: str = "ai4bharat/indictrans2-indic-en-dist-200M"
    indictrans2_indic_indic_model: str = "ai4bharat/indictrans2-indic-indic-dist-320M"
    m2m100_model: str = "facebook/m2m100_418M"
    nllb_model: str = "facebook/nllb-200-distilled-600M"
    translation_beam_size: int = Field(default=4, ge=1, le=10)
    translation_max_tokens: int = Field(default=256, ge=16, le=1024)
    translation_batch_size: int = Field(default=8, ge=1, le=64)

    # --- Text-to-speech ---
    # mms: Meta MMS-TTS (VITS). One small model per language, fast on CPU, no access request.
    #      Licence CC-BY-NC 4.0 (research / non-commercial use only).
    # parler: Parler-TTS family, more natural, named voices; wants a GPU. Licence Apache-2.0.
    tts_engine: Literal["mms", "parler"] = "mms"
    # Used when TTS_ENGINE=parler:
    #   ai4bharat/indic-parler-tts     English + Indian languages (needs a Hugging Face token)
    #   parler-tts/parler-tts-mini-v1  English only (no token needed)
    tts_model: str = "ai4bharat/indic-parler-tts"
    tts_device: Literal["auto", "cpu", "cuda"] = "auto"
    max_tts_characters: int = Field(default=5000, ge=1)
    # Longest piece of text sent to the model at once; longer input is split at sentence ends.
    tts_chunk_characters: int = Field(default=220, ge=50, le=600)
    tts_default_format: Literal["wav", "mp3"] = "mp3"
    tts_mp3_bitrate: str = "128k"
    tts_output_dir: Path = Path("data/tts_output")
    # Generated audio files are deleted after this many hours.
    tts_retention_hours: float = Field(default=24.0, gt=0)
    tts_max_concurrent_jobs: int = Field(default=1, ge=1)
    tts_max_queued_jobs: int = Field(default=4, ge=0)

    # --- Runtime ---
    # Transcriptions running at the same time; more wait in line.
    max_concurrent_jobs: int = Field(default=1, ge=1)
    # Requests allowed to wait before new ones are refused with 429.
    max_queued_jobs: int = Field(default=8, ge=0)
    # Load the models at startup instead of on the first request.
    warmup_models: bool = False
    # POST requests one client address may send per minute; more get 429. 0 turns the limit off.
    rate_limit_per_minute: int = Field(default=60, ge=0)

    # --- Error monitoring (optional) ---
    # Sentry project address; empty turns error reporting off.
    sentry_dsn: str = ""
    sentry_environment: str = "production"
    sentry_traces_sample_rate: float = Field(default=0.0, ge=0.0, le=1.0)

    # --- History ---
    history_enabled: bool = True
    database_path: Path = Path("data/history.sqlite3")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def max_audio_seconds(self) -> float:
        return self.max_audio_minutes * 60.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
