"""HTTP-level tests: real FastAPI app, real audio handling, stand-in models."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from app.container import JobLimiter
from app.engines.translator import TranslationRouter
from app.errors import ServerBusyError
from app.main import create_app
from tests.conftest import make_audio, needs_ffmpeg


def upload(client, path: Path, **form):  # type: ignore[no-untyped-def]
    with path.open("rb") as handle:
        return client.post("/api/stt/transcribe", files={"file": (path.name, handle)}, data=form)


def test_health_reports_models_and_limits(client) -> None:  # type: ignore[no-untyped-def]
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["stt"]["model"] == "fake-whisper" and body["tts"]["model"] == "fake-tts"
    assert body["limits"]["audio_formats"] == ["mp3", "wav", "m4a", "aac", "ogg"]


def test_cors_preflight_is_allowed(client) -> None:  # type: ignore[no-untyped-def]
    response = client.options(
        "/api/stt/transcribe",
        headers={"Origin": "http://localhost:8080", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] in ("*", "http://localhost:8080")


def test_stt_languages_only_lists_what_the_engines_support(client) -> None:  # type: ignore[no-untyped-def]
    languages = {item["code"]: item for item in client.get("/api/stt/languages").json()["languages"]}
    assert set(languages) == {"en", "hi", "te", "ta", "kn", "ml"}
    assert languages["hi"] == {"code": "hi", "name": "Hindi", "native_name": "हिन्दी", "stt": True, "translate": True}
    assert languages["ta"]["translate"] is False  # the translator cannot produce Tamil


@needs_ffmpeg
@pytest.mark.parametrize("ext", ["mp3", "wav", "m4a", "aac", "ogg"])
def test_transcribe_accepts_every_supported_format(client, tmp_path: Path, ext: str) -> None:  # type: ignore[no-untyped-def]
    response = upload(client, make_audio(tmp_path / f"clip.{ext}"), target_language="en")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True
    assert body["original_transcription"] == "नमस्ते दुनिया। मेरे पास 25 किताबें हैं।"
    assert body["detected_source_language"] == {"code": "hi", "name": "Hindi", "native_name": "हिन्दी"}
    assert body["target_language"]["code"] == "en"
    assert body["translation_status"] == "translated"
    assert body["translated_transcription"] == "<en> नमस्ते दुनिया। <en> मेरे पास 25 किताबें हैं।"
    assert body["final_text"] == body["translated_transcription"]
    assert body["processing_duration_seconds"] >= 0 and body["audio_duration_seconds"] > 1


@needs_ffmpeg
def test_same_language_is_not_translated(client, fakes, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    body = upload(client, make_audio(tmp_path / "clip.wav"), target_language="hi").json()
    assert body["translation_status"] == "skipped_same_language"
    assert body["translated_transcription"] is None
    assert body["final_text"] == body["original_transcription"]
    assert fakes[1].calls == []


@needs_ffmpeg
def test_no_target_language_keeps_the_original(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    body = upload(client, make_audio(tmp_path / "clip.wav")).json()
    assert body["translation_status"] == "not_requested" and body["target_language"] is None


def test_unsupported_extension_is_refused(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "clip.flac"
    path.write_bytes(b"fLaC" + b"\x00" * 100)
    response = upload(client, path)
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_AUDIO_FORMAT"
    assert response.json()["success"] is False


def test_non_audio_content_is_refused(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "fake.mp3"
    path.write_text("definitely not an mp3 " * 50)
    response = upload(client, path)
    assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_AUDIO"


@needs_ffmpeg
def test_unsupported_target_language_is_refused(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for target in ("xx", "ta"):
        response = upload(client, make_audio(tmp_path / "clip.wav"), target_language=target)
        assert response.status_code == 422 and response.json()["error"]["code"] == "UNSUPPORTED_LANGUAGE"


@needs_ffmpeg
def test_upload_over_the_size_limit_is_refused(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    big = make_audio(tmp_path / "big.wav", 70)  # about 3 MB; the test limit is 1 MB
    response = upload(client, big)
    assert response.status_code == 413 and response.json()["error"]["code"] == "FILE_TOO_LARGE"


@needs_ffmpeg
def test_audio_over_the_duration_limit_is_refused(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    response = upload(client, make_audio(tmp_path / "long.mp3", 40))  # the test limit is 30 s
    assert response.status_code == 422 and response.json()["error"]["code"] == "AUDIO_TOO_LONG"


@needs_ffmpeg
def test_uploads_are_removed_after_success_and_failure(client, settings, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    upload(client, make_audio(tmp_path / "ok.wav"))
    upload(client, make_audio(tmp_path / "long.mp3", 40))
    bad = tmp_path / "fake.ogg"
    bad.write_text("nope " * 100)
    upload(client, bad)
    assert list(settings.temp_dir.iterdir()) == []


@needs_ffmpeg
def test_history_download_and_delete(client, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    item = upload(client, make_audio(tmp_path / "clip.wav"), target_language="en").json()
    history = client.get("/api/history", params={"kind": "stt"}).json()
    assert history["total"] == 1 and history["items"][0]["id"] == item["id"]
    assert history["items"][0]["data"]["filename"] == "clip.wav"

    download = client.get(f"/api/stt/transcriptions/{item['id']}/download", params={"variant": "original"})
    assert download.status_code == 200 and download.text == item["original_transcription"]
    assert "attachment" in download.headers["content-disposition"]

    assert client.delete(f"/api/history/{item['id']}").status_code == 204
    assert client.get("/api/history").json()["total"] == 0
    assert client.delete(f"/api/history/{item['id']}").status_code == 404


def test_translate_endpoint(client) -> None:  # type: ignore[no-untyped-def]
    body = client.post("/api/translate", json={"text": "Hello.", "source_language": "en", "target_language": "hi"}).json()
    assert body["translation_status"] == "translated" and body["translated_text"] == "<hi> Hello."
    same = client.post("/api/translate", json={"text": "Hello.", "source_language": "en", "target_language": "en"}).json()
    assert same["translation_status"] == "skipped_same_language"


# ----- text-to-speech -----

def test_tts_languages_come_from_the_model(client) -> None:  # type: ignore[no-untyped-def]
    body = client.get("/api/tts/languages").json()
    assert [language["code"] for language in body["languages"]] == ["en", "hi"]
    assert [voice["id"] for voice in body["languages"][0]["voices"]] == ["mary", "thoma"]
    assert body["max_characters"] == 600


def test_generate_wav_and_play_it(client) -> None:  # type: ignore[no-untyped-def]
    response = client.post("/api/tts/generate", json={"text": "Hello world.", "language": "en", "format": "wav"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True and body["audio_format"] == "wav" and body["mime_type"] == "audio/wav"
    assert body["language"]["code"] == "en" and body["voice"]["id"] == "mary"
    assert body["audio_duration_seconds"] > 0.3 and body["processing_duration_seconds"] >= 0

    audio = client.get(body["audio_url"])
    assert audio.status_code == 200 and audio.headers["content-type"] == "audio/wav"
    assert audio.content[:4] == b"RIFF"
    as_file = client.get(body["audio_url"], params={"download": 1})
    assert "attachment" in as_file.headers["content-disposition"]

    assert client.get("/api/history", params={"kind": "tts"}).json()["items"][0]["id"] == body["id"]
    assert client.delete(f"/api/history/{body['id']}").status_code == 204
    assert client.get(body["audio_url"]).status_code == 404


@needs_ffmpeg
def test_generate_mp3(client) -> None:  # type: ignore[no-untyped-def]
    body = client.post("/api/tts/generate", json={"text": "नमस्ते दुनिया।", "language": "hi", "format": "mp3"}).json()
    assert body["audio_format"] == "mp3" and body["voice"] is None
    audio = client.get(body["audio_url"])
    assert audio.headers["content-type"] == "audio/mpeg" and len(audio.content) > 500


def test_long_text_is_split_into_chunks(client, fakes) -> None:  # type: ignore[no-untyped-def]
    text = "This sentence is here to make the text long. " * 10
    body = client.post("/api/tts/generate", json={"text": text, "language": "en", "format": "wav"}).json()
    assert body["chunks"] > 1 and len(fakes[2].calls) == body["chunks"]
    assert all(len(chunk) <= 80 for chunk in fakes[2].calls)


@pytest.mark.parametrize(
    ("payload", "status", "code"),
    [
        ({"text": "   ", "language": "en"}, 422, "INVALID_TEXT"),
        ({"text": "?!...", "language": "en"}, 422, "INVALID_TEXT"),
        ({"text": "", "language": "en"}, 422, "VALIDATION_ERROR"),
        ({"text": "x" * 601, "language": "en"}, 422, "TEXT_TOO_LONG"),
        ({"text": "Hello", "language": "ta"}, 422, "UNSUPPORTED_LANGUAGE"),
        ({"text": "Hello", "language": "zz"}, 422, "UNSUPPORTED_LANGUAGE"),
        ({"text": "Hello", "language": "en", "voice": {"voice": "nobody"}}, 422, "UNSUPPORTED_VOICE"),
        ({"text": "Hello", "language": "en", "format": "flac"}, 422, "VALIDATION_ERROR"),
        ({"language": "en"}, 422, "VALIDATION_ERROR"),
    ],
)
def test_invalid_tts_requests(client, fakes, payload, status, code) -> None:  # type: ignore[no-untyped-def]
    response = client.post("/api/tts/generate", json=payload)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert fakes[2].calls == []


@pytest.mark.parametrize("name", ["../history.sqlite3", "..%2F..%2Fetc%2Fpasswd", "abc.wav", "x" * 32 + ".exe"])
def test_audio_route_only_serves_generated_files(client, name: str) -> None:  # type: ignore[no-untyped-def]
    assert client.get(f"/api/tts/audio/{name}").status_code == 404


def test_expired_audio_is_cleaned_up(client, settings) -> None:  # type: ignore[no-untyped-def]
    import os
    import time

    body = client.post("/api/tts/generate", json={"text": "Hello.", "language": "en", "format": "wav"}).json()
    path = settings.tts_output_dir / body["audio_url"].rsplit("/", 1)[1]
    old = time.time() - 48 * 3600
    os.utime(path, (old, old))
    client.post("/api/tts/generate", json={"text": "Again.", "language": "en", "format": "wav"})
    assert not path.exists()
    assert not any(p.name.endswith(".part") for p in settings.tts_output_dir.iterdir())


def test_post_requests_over_the_per_minute_limit_are_refused(settings, fakes) -> None:  # type: ignore[no-untyped-def]
    recognizer, translator, synthesizer = fakes
    limited = settings.model_copy(update={"rate_limit_per_minute": 2})
    app = create_app(limited, recognizer=recognizer, translation=TranslationRouter([translator]), synthesizer=synthesizer)
    body = {"text": "hello", "source_language": "en", "target_language": "en"}
    with TestClient(app) as test_client:
        statuses = [test_client.post("/api/translate", json=body).status_code for _ in range(3)]
        refused = test_client.post("/api/translate", json=body, headers={"Origin": "http://localhost:3000"})
        # Reading is never limited: the status check and audio playback keep working.
        assert test_client.get("/api/health").status_code == 200
    assert statuses[:2] == [statuses[0]] * 2 and statuses[0] != 429
    assert statuses[2] == 429
    assert refused.json()["error"]["code"] == "RATE_LIMITED"
    assert int(refused.headers["retry-after"]) >= 1
    assert refused.headers["access-control-allow-origin"] == "*"


def test_limiter_runs_one_queues_one_and_refuses_the_rest() -> None:
    async def scenario() -> list[str]:
        limiter = JobLimiter(max_concurrent=1, max_queued=1, what="test")
        events: list[str] = []
        release = asyncio.Event()

        async def job(name: str) -> None:
            try:
                async with limiter.slot():
                    events.append(f"{name}:start")
                    await release.wait()
            except ServerBusyError:
                events.append(f"{name}:refused")

        first = asyncio.create_task(job("a"))
        await asyncio.sleep(0.01)
        second = asyncio.create_task(job("b"))
        await asyncio.sleep(0.01)
        await job("c")
        release.set()
        await asyncio.gather(first, second)
        return events

    assert asyncio.run(scenario()) == ["a:start", "c:refused", "b:start"]
