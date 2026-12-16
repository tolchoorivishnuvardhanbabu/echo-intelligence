"""AudioProcessingService: every audio operation the two modules need, in one place."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from app.audio.postprocess import MIME_TYPES, encode_mp3, encode_wav, finalize, join_with_pauses, trim_silence
from app.audio.preprocess import preprocess_audio
from app.audio.validation import AudioInfo, probe_audio, validate_extension, validate_signature
from app.config import Settings


class AudioProcessingService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def ffmpeg_available(self) -> bool:
        return (
            shutil.which(self._settings.ffmpeg_binary) is not None
            and shutil.which(self._settings.ffprobe_binary) is not None
        )

    # ----- input side (speech-to-text) -----

    def validate_filename(self, filename: str | None) -> str:
        """Checks the extension; returns it in lower case."""
        return validate_extension(filename)

    def inspect(self, path: Path, extension: str) -> AudioInfo:
        """Checks the real content (magic bytes, then ffprobe) and the duration limit."""
        validate_signature(path, extension)
        return probe_audio(
            path, ffprobe_binary=self._settings.ffprobe_binary, max_seconds=self._settings.max_audio_seconds
        )

    def load_for_recognition(self, path: Path, info: AudioInfo) -> np.ndarray:
        """Decodes to 16 kHz mono float32 and boosts quiet recordings."""
        return preprocess_audio(
            path,
            ffmpeg_binary=self._settings.ffmpeg_binary,
            normalize=self._settings.audio_normalize,
            timeout_seconds=max(120.0, info.duration_seconds),
        )

    # ----- output side (text-to-speech) -----

    def trim(self, audio: np.ndarray, sample_rate: int) -> np.ndarray:
        return trim_silence(audio, sample_rate)

    def assemble(self, pieces: list[np.ndarray], pauses_ms: list[int], sample_rate: int) -> np.ndarray:
        """Joins chunks with pauses, normalizes the level and adds short fades."""
        return finalize(join_with_pauses(pieces, pauses_ms, sample_rate), sample_rate)

    def encode(self, audio: np.ndarray, sample_rate: int, audio_format: str) -> bytes:
        if audio_format == "mp3":
            return encode_mp3(
                audio, sample_rate,
                ffmpeg_binary=self._settings.ffmpeg_binary, bitrate=self._settings.tts_mp3_bitrate,
            )
        return encode_wav(audio, sample_rate)

    @staticmethod
    def mime_type(audio_format: str) -> str:
        return MIME_TYPES[audio_format]
