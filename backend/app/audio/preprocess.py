"""Audio preprocessing: FFmpeg decodes any accepted format to what Whisper expects."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

import numpy as np

from app.errors import DependencyMissingError, InvalidAudioError, NoSpeechDetectedError

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
# Speech quieter than this (RMS, dBFS) is boosted before recognition.
QUIET_RMS_DBFS = -30.0
TARGET_RMS_DBFS = -20.0
PEAK_CEILING = 0.97
SILENCE_PEAK = 1e-4


def decode_to_pcm(path: Path, *, ffmpeg_binary: str, timeout_seconds: float) -> np.ndarray:
    """Decodes to 16 kHz mono float32 PCM.

    FFmpeg writes raw samples to a pipe, and NumPy wraps those bytes directly
    (``np.frombuffer``), so the decoded audio exists in memory exactly once.
    """
    command = [
        ffmpeg_binary, "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(path),
        "-vn",                      # ignore cover art / video streams
        "-ac", "1",                 # mono
        "-ar", str(SAMPLE_RATE),    # 16 kHz
        "-af", "highpass=f=50",     # remove DC offset and rumble below speech
        "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1",
    ]
    try:
        completed = subprocess.run(command, capture_output=True, timeout=timeout_seconds)
    except FileNotFoundError as exc:
        raise DependencyMissingError(
            "FFmpeg is not installed on the server.", details={"binary": ffmpeg_binary}
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise InvalidAudioError("Decoding the audio took too long; the file may be damaged.") from exc
    if completed.returncode != 0:
        raise InvalidAudioError(
            "The audio could not be decoded; the file may be damaged.",
            details={"ffmpeg": completed.stderr.decode("utf-8", "replace").strip()[-300:]},
        )
    usable = len(completed.stdout) - (len(completed.stdout) % 4)
    audio = np.frombuffer(completed.stdout, dtype=np.float32, count=usable // 4)
    if audio.size == 0:
        raise InvalidAudioError("The file contains no audio samples.")
    return audio


def rms_dbfs(audio: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    return -120.0 if rms <= 0 else 20.0 * float(np.log10(rms))


def normalize_loudness(audio: np.ndarray) -> np.ndarray:
    """Boosts quiet recordings towards -20 dBFS without clipping.

    Audio that is already loud enough is returned as it is (no copy).
    """
    peak = float(np.max(np.abs(audio)))
    level = rms_dbfs(audio)
    if level >= QUIET_RMS_DBFS or peak <= 0:
        return audio
    gain = min(10.0 ** ((TARGET_RMS_DBFS - level) / 20.0), PEAK_CEILING / peak)
    if gain <= 1.0:
        return audio
    logger.info("normalizing quiet audio", extra={"rms_dbfs": round(level, 1), "gain": round(gain, 2)})
    return (audio * np.float32(gain)).astype(np.float32, copy=False)


def preprocess_audio(
    path: Path, *, ffmpeg_binary: str, normalize: bool, timeout_seconds: float = 600.0
) -> np.ndarray:
    audio = decode_to_pcm(path, ffmpeg_binary=ffmpeg_binary, timeout_seconds=timeout_seconds)
    if float(np.max(np.abs(audio))) < SILENCE_PEAK:
        raise NoSpeechDetectedError("The recording is silent; no speech was found.")
    return normalize_loudness(audio) if normalize else audio
