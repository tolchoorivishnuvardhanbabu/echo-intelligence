"""Post-processing and encoding of generated speech."""

from __future__ import annotations

import io
import subprocess
import wave

import numpy as np

from app.errors import AppError, DependencyMissingError

SILENCE_THRESHOLD = 0.008


def trim_silence(audio: np.ndarray, sample_rate: int, keep_ms: int = 40) -> np.ndarray:
    """Cuts leading and trailing silence, keeping a short margin so words are not clipped."""
    if audio.size == 0:
        return audio
    loud = np.flatnonzero(np.abs(audio) > SILENCE_THRESHOLD)
    if loud.size == 0:
        return audio[:0]
    margin = int(sample_rate * keep_ms / 1000)
    start = max(int(loud[0]) - margin, 0)
    end = min(int(loud[-1]) + margin + 1, audio.size)
    return audio[start:end]


def join_with_pauses(chunks: list[np.ndarray], pauses_ms: list[int], sample_rate: int) -> np.ndarray:
    """Concatenates chunks; pauses_ms[i] is the silence placed after chunk i (last one unused)."""
    pieces: list[np.ndarray] = []
    for index, chunk in enumerate(chunks):
        pieces.append(chunk.astype(np.float32, copy=False))
        if index < len(chunks) - 1:
            pieces.append(np.zeros(int(sample_rate * pauses_ms[index] / 1000), dtype=np.float32))
    return np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)


def finalize(audio: np.ndarray, sample_rate: int, peak: float = 0.89, fade_ms: int = 8) -> np.ndarray:
    """Peak-normalizes to about -1 dBFS and adds short fades to avoid clicks."""
    audio = audio.astype(np.float32, copy=True)
    top = float(np.max(np.abs(audio))) if audio.size else 0.0
    if top > 0:
        audio *= np.float32(peak / top)
    fade = min(int(sample_rate * fade_ms / 1000), audio.size // 2)
    if fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        audio[:fade] *= ramp
        audio[-fade:] *= ramp[::-1]
    return audio


def to_pcm16(audio: np.ndarray) -> bytes:
    return (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def encode_wav(audio: np.ndarray, sample_rate: int) -> bytes:
    """16-bit mono PCM WAV."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(sample_rate)
        writer.writeframes(to_pcm16(audio))
    return buffer.getvalue()


def encode_mp3(audio: np.ndarray, sample_rate: int, *, ffmpeg_binary: str, bitrate: str = "128k") -> bytes:
    """MP3 through FFmpeg (libmp3lame); PCM goes in on stdin, MP3 comes out on stdout."""
    command = [
        ffmpeg_binary, "-nostdin", "-hide_banner", "-loglevel", "error",
        "-f", "s16le", "-ar", str(sample_rate), "-ac", "1", "-i", "pipe:0",
        "-codec:a", "libmp3lame", "-b:a", bitrate, "-f", "mp3", "pipe:1",
    ]
    try:
        completed = subprocess.run(command, input=to_pcm16(audio), capture_output=True, timeout=300)
    except FileNotFoundError as exc:
        raise DependencyMissingError(
            "FFmpeg is not installed on the server, so MP3 cannot be produced. Choose WAV instead."
        ) from exc
    if completed.returncode != 0 or not completed.stdout:
        raise AppError(
            "The audio could not be encoded as MP3.",
            details={"ffmpeg": completed.stderr.decode("utf-8", "replace").strip()[-300:]},
        )
    return completed.stdout


MIME_TYPES = {"wav": "audio/wav", "mp3": "audio/mpeg"}
