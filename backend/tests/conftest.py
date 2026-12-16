"""Shared fixtures. Unit tests swap the heavy models for small stand-ins; the audio work
(FFmpeg, validation, encoding) and the whole HTTP layer are real."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.engines.recognizer import LanguageDetection, Transcription, TranscriptSegment
from app.engines.synthesizer import Voice
from app.engines.translator import TranslationRouter, Translator
from app.main import create_app

FFMPEG = shutil.which("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="FFmpeg is not installed")

_CODECS = {
    "wav": ["-c:a", "pcm_s16le"],
    "mp3": ["-c:a", "libmp3lame", "-b:a", "64k"],
    "ogg": ["-c:a", "libvorbis"],
    "m4a": ["-c:a", "aac"],
    "aac": ["-c:a", "aac", "-f", "adts"],
}


def make_audio(path: Path, seconds: float = 2.0, volume: float = 0.5) -> Path:
    """Writes a tone in the format given by the file extension."""
    ext = path.suffix.lstrip(".")
    subprocess.run(
        [FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"sine=frequency=440:sample_rate=22050:duration={seconds}",
         "-af", f"volume={volume}", "-ac", "1", *_CODECS[ext], str(path)],
        check=True,
    )
    return path


class FakeRecognizer:
    model_name = "fake-whisper"
    loaded = True

    def __init__(self) -> None:
        self.language = "hi"
        self.text = "नमस्ते दुनिया। मेरे पास 25 किताबें हैं।"

    def load(self) -> None: ...

    def supported_languages(self) -> set[str]:
        return {"en", "hi", "te", "ta", "kn", "ml"}

    def detect_language(self, audio: np.ndarray) -> LanguageDetection:
        return LanguageDetection(self.language, 0.97)

    def transcribe(self, audio: np.ndarray, language: str) -> Transcription:
        return Transcription(self.text, [TranscriptSegment(0.0, 2.0, self.text)])


class FakeTranslator(Translator):
    name = "fake-mt"
    loaded = True

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str, str]] = []

    def supports(self, source: str, target: str) -> bool:
        return source != target and {source, target} <= {"en", "hi", "te"}

    def model_for(self, source: str, target: str) -> str:
        return "fake-mt-model"

    def load(self, source: str, target: str) -> None: ...

    def translate(self, sentences: list[str], source: str, target: str) -> list[str]:
        self.calls.append((sentences, source, target))
        return [f"<{target}> {sentence}" for sentence in sentences]


class FakeSynthesizer:
    model_name = "fake-tts"
    loaded = True
    device = "cpu"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def load(self) -> None: ...

    def languages(self) -> dict[str, tuple[Voice, ...]]:
        return {"en": (Voice("mary", "Mary", "female"), Voice("thoma", "Thoma", "male")), "hi": ()}

    def synthesize(self, text, language, voice, speed):  # type: ignore[no-untyped-def]
        self.calls.append(text)
        t = np.arange(8000, dtype=np.float32) / 16000.0
        return (0.4 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), 16000


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        log_json=False,
        log_level="WARNING",
        database_path=tmp_path / "history.sqlite3",
        tts_output_dir=tmp_path / "tts",
        temp_dir=tmp_path / "uploads",
        max_upload_mb=1,
        max_audio_minutes=0.5,
        max_tts_characters=600,
        tts_chunk_characters=80,
        stt_model="small",
        stt_device="cpu",
    )


@pytest.fixture
def fakes() -> tuple[FakeRecognizer, FakeTranslator, FakeSynthesizer]:
    return FakeRecognizer(), FakeTranslator(), FakeSynthesizer()


@pytest.fixture
def client(settings: Settings, fakes) -> TestClient:  # type: ignore[no-untyped-def]
    recognizer, translator, synthesizer = fakes
    app = create_app(
        settings, recognizer=recognizer, translation=TranslationRouter([translator]), synthesizer=synthesizer
    )
    with TestClient(app) as test_client:
        yield test_client
