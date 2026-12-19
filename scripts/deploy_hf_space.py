"""Publishes the speech server (backend/) as a Docker Space on Hugging Face.

    pip install -U huggingface_hub
    hf auth login                       # or set HF_TOKEN (a token with write access)
    python scripts/deploy_hf_space.py <username>/speech-intelligence-api \
        --cors https://your-app.lovable.app

Run it again after changing the server code: it uploads the new files and the Space rebuilds.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("space", help="Space id, e.g. your-username/speech-intelligence-api")
    parser.add_argument("--cors", default="*", help="Browser addresses allowed to call the API, comma-separated")
    parser.add_argument("--stt-model", default="small", help="Whisper size baked into the image")
    parser.add_argument("--private", action="store_true", help="Create the Space as private")
    args = parser.parse_args()

    api = HfApi()
    api.create_repo(args.space, repo_type="space", space_sdk="docker", private=args.private, exist_ok=True)
    # Set before the upload so the first build already uses them. STT_MODEL is read both while
    # building (which model to bake in) and while running.
    for key, value in {"CORS_ORIGINS": args.cors, "STT_MODEL": args.stt_model, "WARMUP_MODELS": "true"}.items():
        api.add_space_variable(args.space, key, value)
    api.upload_folder(
        repo_id=args.space,
        repo_type="space",
        folder_path=ROOT / "backend",
        ignore_patterns=["data/**", ".env", "**/__pycache__/**", ".pytest_cache/**", "tests/**", "README.md"],
        commit_message="Deploy speech server",
    )
    api.upload_file(
        repo_id=args.space,
        repo_type="space",
        path_or_fileobj=ROOT / "deploy" / "huggingface" / "README.md",
        path_in_repo="README.md",
        commit_message="Space configuration",
    )
    owner, name = args.space.split("/", 1)
    host = "https://" + f"{owner}-{name}".lower().replace("_", "-").replace(".", "-") + ".hf.space"
    print(f"Uploaded. Build log: https://huggingface.co/spaces/{args.space}?logs=build")
    print(f"When the build finishes, the API answers at {host}/api/health")


if __name__ == "__main__":
    main()
