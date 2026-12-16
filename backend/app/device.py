"""Hardware detection and model-size selection."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class WhisperProfile:
    name: str
    parameters: str
    # Rough memory needs: GPU with float16, CPU with int8.
    gpu_memory_gb: float
    cpu_memory_gb: float
    note: str


# The sizes evaluated for this project, smallest first.
WHISPER_PROFILES: tuple[WhisperProfile, ...] = (
    WhisperProfile("tiny", "39M", 1.0, 1.0, "Fastest; weak on non-English and noisy audio."),
    WhisperProfile("base", "74M", 1.0, 1.0, "Fast; usable for clear speech in major languages."),
    WhisperProfile("small", "244M", 2.0, 2.0, "Good CPU default; real-time on a modern CPU."),
    WhisperProfile("medium", "769M", 5.0, 4.0, "Clearly better for Indian languages; slow on CPU."),
    WhisperProfile("large-v3-turbo", "809M", 6.0, 4.0, "Near large-v3 accuracy, much faster; GPU default."),
    WhisperProfile("large-v3", "1550M", 10.0, 8.0, "Best accuracy; needs a large GPU."),
)

VALID_WHISPER_MODELS = {profile.name for profile in WHISPER_PROFILES} | {"turbo", "large-v2"}


@dataclass(frozen=True, slots=True)
class RuntimeInfo:
    device: str
    compute_type: str
    stt_model: str
    gpu_memory_gb: float | None
    system_memory_gb: float | None
    cpu_count: int


def cuda_available() -> bool:
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:  # noqa: BLE001 - any failure means "no usable GPU"
        return False


def gpu_memory_gb() -> float | None:
    """Total memory of the first GPU, from nvidia-smi."""
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout
        return round(float(out.strip().splitlines()[0]) / 1024.0, 1)
    except Exception:  # noqa: BLE001
        return None


def system_memory_gb() -> float | None:
    try:
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3, 1)
    except (ValueError, OSError, AttributeError):
        return None


def select_whisper_model(
    device: str, gpu_gb: float | None, ram_gb: float | None, cpu_count: int
) -> str:
    """Largest model that fits the hardware with headroom for the translation model."""
    if device == "cuda":
        vram = gpu_gb or 0.0
        if vram >= 10:
            return "large-v3"
        if vram >= 6:
            return "large-v3-turbo"
        if vram >= 5:
            return "medium"
        if vram >= 2:
            return "small"
        return "base"
    ram = ram_gb or 0.0
    if ram >= 16 and cpu_count >= 8:
        return "medium"
    if ram >= 8 and cpu_count >= 4:
        return "small"
    if ram >= 4:
        return "base"
    return "tiny"


def resolve_compute_type(device: str, preference: str) -> str:
    if preference != "auto":
        return preference
    return "float16" if device == "cuda" else "int8"


def resolve_runtime(stt_model: str, stt_device: str, stt_compute_type: str) -> RuntimeInfo:
    device = stt_device
    if device == "auto":
        device = "cuda" if cuda_available() else "cpu"
    elif device == "cuda" and not cuda_available():
        logger.warning("STT_DEVICE=cuda but no CUDA device is usable; falling back to CPU")
        device = "cpu"
    gpu_gb = gpu_memory_gb() if device == "cuda" else None
    ram_gb = system_memory_gb()
    cpu_count = os.cpu_count() or 1
    model = stt_model
    if model == "auto":
        model = select_whisper_model(device, gpu_gb, ram_gb, cpu_count)
    return RuntimeInfo(
        device=device,
        compute_type=resolve_compute_type(device, stt_compute_type),
        stt_model=model,
        gpu_memory_gb=gpu_gb,
        system_memory_gb=ram_gb,
        cpu_count=cpu_count,
    )
