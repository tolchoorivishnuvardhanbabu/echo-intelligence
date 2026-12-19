"""Downloads the models the server is configured to use, so the first request does not wait.

Run from the backend folder:  python scripts/download_models.py
It reads the same settings as the server (environment variables or .env). The Docker image runs
it at build time. Set TTS_PRELOAD_LANGUAGES to a comma-separated list of language codes to choose
which MMS-TTS voices are fetched now; the others download the first time they are used.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.device import resolve_runtime  # noqa: E402
from app.engines.synthesizer import MMS_MODELS  # noqa: E402


def main() -> None:
    settings = get_settings()
    runtime = resolve_runtime(settings.stt_model, settings.stt_device, settings.stt_compute_type)

    from faster_whisper.utils import download_model

    print(f"[1/3] Speech recognition: Faster-Whisper {runtime.stt_model}", flush=True)
    download_model(runtime.stt_model)

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    translation = {"nllb": settings.nllb_model, "m2m100": settings.m2m100_model}.get(settings.translation_engine)
    if translation:
        print(f"[2/3] Translation: {translation}", flush=True)
        AutoTokenizer.from_pretrained(translation)
        AutoModelForSeq2SeqLM.from_pretrained(translation)
    else:
        print(f"[2/3] Translation engine '{settings.translation_engine}': downloads on first use", flush=True)

    if settings.tts_engine == "mms":
        from transformers import VitsModel

        wanted = [c.strip() for c in os.environ.get("TTS_PRELOAD_LANGUAGES", "en,hi,te,ta,kn,ml").split(",") if c.strip()]
        unknown = [code for code in wanted if code not in MMS_MODELS]
        if unknown:
            raise SystemExit(f"TTS_PRELOAD_LANGUAGES has languages MMS-TTS does not cover: {', '.join(unknown)}")
        for code in wanted:
            model_id = f"facebook/mms-tts-{MMS_MODELS[code]}"
            print(f"[3/3] Speech generation: {model_id}", flush=True)
            AutoTokenizer.from_pretrained(model_id)
            VitsModel.from_pretrained(model_id)
    else:
        print(f"[3/3] Speech engine '{settings.tts_engine}' ({settings.tts_model}): downloads on first use", flush=True)
    print("Models ready.", flush=True)


if __name__ == "__main__":
    main()
