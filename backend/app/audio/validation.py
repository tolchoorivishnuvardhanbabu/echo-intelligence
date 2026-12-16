"""Upload validation: file extension, real container signature, and an ffprobe check."""

from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.errors import (
    AudioTooLongError,
    DependencyMissingError,
    InvalidAudioError,
    UnsupportedAudioFormatError,
)

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS: tuple[str, ...] = ("mp3", "wav", "m4a", "aac", "ogg")

# Which real containers each extension may hold.
_EXPECTED_CONTAINERS: dict[str, set[str]] = {
    "mp3": {"mp3"},
    "wav": {"wav"},
    "m4a": {"mp4"},
    "aac": {"aac", "mp4"},
    "ogg": {"ogg"},
}


@dataclass(frozen=True, slots=True)
class AudioInfo:
    duration_seconds: float
    codec: str
    sample_rate: int
    channels: int
    container: str


def validate_extension(filename: str | None) -> str:
    """Returns the lower-case extension, or raises when it is not an accepted format."""
    ext = Path(filename or "").suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        shown = f'".{ext}"' if ext else "A file without an extension"
        raise UnsupportedAudioFormatError(
            f"{shown} is not supported. Upload an MP3, WAV, M4A, AAC or OGG file.",
            details={"extension": ext, "allowed": list(ALLOWED_EXTENSIONS)},
        )
    return ext


def sniff_container(header: bytes) -> str | None:
    """Identifies the container from the first bytes of the file (magic numbers)."""
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "wav"
    if header[:4] == b"OggS":
        return "ogg"
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "mp4"
    if header[:4] == b"ADIF":
        return "aac"
    if header[:3] == b"ID3":
        return "mp3"
    if len(header) >= 2 and header[0] == 0xFF:
        second = header[1]
        # ADTS AAC: 12 sync bits, then layer bits == 00.
        if second & 0xF6 == 0xF0:
            return "aac"
        # MPEG audio frame: 11 sync bits, layer bits != 00.
        if second & 0xE0 == 0xE0 and second & 0x06 != 0x00:
            return "mp3"
    return None


def validate_signature(path: Path, extension: str) -> str:
    """Checks that the bytes really are audio in an accepted container, whatever the name says."""
    with path.open("rb") as handle:
        header = handle.read(16)
    if not header:
        raise InvalidAudioError("The uploaded file is empty.")
    container = sniff_container(header)
    if container is None:
        raise InvalidAudioError(
            f"The file has a .{extension} name, but its content is not MP3, WAV, M4A, AAC or OGG audio.",
            details={"extension": extension},
        )
    if container not in _EXPECTED_CONTAINERS[extension]:
        # A mislabelled but accepted format (for example WAV data in a .mp3 file) still decodes.
        logger.warning(
            "file extension does not match content",
            extra={"extension": extension, "detected_container": container},
        )
    return container


def probe_audio(path: Path, *, ffprobe_binary: str, max_seconds: float) -> AudioInfo:
    """Asks ffprobe for the audio stream and duration; rejects unreadable or over-long audio."""
    command = [
        ffprobe_binary, "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels,duration:format=duration,format_name",
        "-of", "json", str(path),
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except FileNotFoundError as exc:
        raise DependencyMissingError(
            "FFmpeg (ffprobe) is not installed on the server.", details={"binary": ffprobe_binary}
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise InvalidAudioError("The audio file could not be read in time; it may be damaged.") from exc

    if completed.returncode != 0:
        raise InvalidAudioError(
            "The audio file is damaged or is not valid audio.",
            details={"ffprobe": completed.stderr.strip()[-300:]},
        )
    try:
        data = json.loads(completed.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise InvalidAudioError("The audio file could not be analysed.") from exc

    streams = data.get("streams") or []
    if not streams:
        raise InvalidAudioError("The file contains no audio track.")
    stream = streams[0]
    fmt = data.get("format") or {}

    def as_float(value: object) -> float:
        try:
            return float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 0.0

    duration = as_float(stream.get("duration")) or as_float(fmt.get("duration"))
    if duration <= 0:
        raise InvalidAudioError("The audio file has no playable content.")
    if duration > max_seconds:
        raise AudioTooLongError(
            f"The recording is {duration / 60:.1f} minutes long; the limit is {max_seconds / 60:.0f} minutes.",
            details={"duration_seconds": round(duration, 2), "max_seconds": max_seconds},
        )
    return AudioInfo(
        duration_seconds=duration,
        codec=str(stream.get("codec_name") or "unknown"),
        sample_rate=int(as_float(stream.get("sample_rate"))),
        channels=int(as_float(stream.get("channels"))),
        container=str(fmt.get("format_name") or "unknown"),
    )
