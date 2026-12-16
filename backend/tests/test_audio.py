from pathlib import Path

import numpy as np
import pytest

from app.audio.postprocess import encode_mp3, encode_wav, finalize, join_with_pauses, trim_silence
from app.audio.preprocess import SAMPLE_RATE, normalize_loudness, preprocess_audio, rms_dbfs
from app.audio.validation import probe_audio, sniff_container, validate_extension, validate_signature
from app.errors import (
    AudioTooLongError,
    InvalidAudioError,
    NoSpeechDetectedError,
    UnsupportedAudioFormatError,
)
from tests.conftest import make_audio, needs_ffmpeg


@pytest.mark.parametrize("name", ["a.mp3", "b.WAV", "c.m4a", "d.aac", "e.ogg"])
def test_accepted_extensions(name: str) -> None:
    assert validate_extension(name) == name.rsplit(".", 1)[1].lower()


@pytest.mark.parametrize("name", ["a.flac", "b.mp4", "c.txt", "noextension", "x.exe", None])
def test_rejected_extensions(name: str | None) -> None:
    with pytest.raises(UnsupportedAudioFormatError):
        validate_extension(name)


@needs_ffmpeg
@pytest.mark.parametrize(
    ("ext", "container"), [("wav", "wav"), ("mp3", "mp3"), ("ogg", "ogg"), ("m4a", "mp4"), ("aac", "aac")]
)
def test_real_files_are_recognised_by_content(tmp_path: Path, ext: str, container: str) -> None:
    path = make_audio(tmp_path / f"tone.{ext}", 1.0)
    assert sniff_container(path.read_bytes()[:16]) == container
    assert validate_signature(path, ext) == container
    info = probe_audio(path, ffprobe_binary="ffprobe", max_seconds=60)
    assert info.duration_seconds == pytest.approx(1.0, abs=0.2)


def test_text_file_renamed_to_mp3_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "notes.mp3"
    path.write_text("this is not audio at all, just text " * 20)
    with pytest.raises(InvalidAudioError):
        validate_signature(path, "mp3")


def test_empty_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "empty.wav"
    path.touch()
    with pytest.raises(InvalidAudioError):
        validate_signature(path, "wav")


@needs_ffmpeg
def test_corrupt_audio_with_valid_header_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "broken.ogg"
    path.write_bytes(b"OggS" + b"\x00\x13\x37" * 500)
    assert validate_signature(path, "ogg") == "ogg"
    with pytest.raises(InvalidAudioError):
        probe_audio(path, ffprobe_binary="ffprobe", max_seconds=60)


@needs_ffmpeg
def test_audio_over_the_duration_limit_is_rejected(tmp_path: Path) -> None:
    path = make_audio(tmp_path / "long.mp3", 12.0)
    with pytest.raises(AudioTooLongError):
        probe_audio(path, ffprobe_binary="ffprobe", max_seconds=10)


@needs_ffmpeg
def test_preprocess_gives_16khz_mono_float32(tmp_path: Path) -> None:
    path = make_audio(tmp_path / "tone.mp3", 2.0)
    audio = preprocess_audio(path, ffmpeg_binary="ffmpeg", normalize=True)
    assert audio.dtype == np.float32 and audio.ndim == 1
    assert audio.size == pytest.approx(2.0 * SAMPLE_RATE, rel=0.05)


@needs_ffmpeg
def test_quiet_audio_is_boosted_and_loud_audio_is_untouched(tmp_path: Path) -> None:
    quiet = preprocess_audio(make_audio(tmp_path / "quiet.wav", 1.0, volume=0.01), ffmpeg_binary="ffmpeg", normalize=False)
    boosted = normalize_loudness(quiet)
    assert rms_dbfs(boosted) > rms_dbfs(quiet) + 6
    assert float(np.max(np.abs(boosted))) <= 1.0
    loud = preprocess_audio(make_audio(tmp_path / "loud.wav", 1.0, volume=0.8), ffmpeg_binary="ffmpeg", normalize=False)
    assert normalize_loudness(loud) is loud  # no copy when nothing needs changing


@needs_ffmpeg
def test_silent_recording_reports_no_speech(tmp_path: Path) -> None:
    path = make_audio(tmp_path / "silent.wav", 1.0, volume=0.0)
    with pytest.raises(NoSpeechDetectedError):
        preprocess_audio(path, ffmpeg_binary="ffmpeg", normalize=True)


def _tone(seconds: float = 0.5, rate: int = 16000) -> np.ndarray:
    t = np.arange(int(seconds * rate), dtype=np.float32) / rate
    return (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def test_trim_silence_removes_padding() -> None:
    padded = np.concatenate([np.zeros(8000, np.float32), _tone(), np.zeros(8000, np.float32)])
    trimmed = trim_silence(padded, 16000)
    assert 8000 <= trimmed.size < 8000 + 2 * 800


def test_join_adds_pauses_between_chunks_only() -> None:
    joined = join_with_pauses([_tone(), _tone()], [250, 550], 16000)
    assert joined.size == 8000 + 4000 + 8000


def test_finalize_normalizes_peak() -> None:
    assert float(np.max(np.abs(finalize(_tone(), 16000)))) == pytest.approx(0.89, abs=0.01)


def test_wav_encoding_is_valid() -> None:
    import io
    import wave

    with wave.open(io.BytesIO(encode_wav(_tone(), 16000))) as reader:
        assert (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) == (1, 2, 16000)
        assert reader.getnframes() == 8000


@needs_ffmpeg
def test_mp3_encoding_is_valid() -> None:
    data = encode_mp3(_tone(1.0), 16000, ffmpeg_binary="ffmpeg")
    assert sniff_container(data[:16]) == "mp3" and len(data) > 1000
