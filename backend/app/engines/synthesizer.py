"""Text-to-speech engines: MMS-TTS (default) and the Parler-TTS family."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import numpy as np

from app.config import Settings
from app.errors import ModelUnavailableError
from app.languages import LANGUAGES
from app.model_registry import ModelRegistry

logger = logging.getLogger(__name__)

Speed = Literal["slow", "normal", "fast"]


@dataclass(frozen=True, slots=True)
class Voice:
    id: str
    name: str
    gender: Literal["female", "male"]


def _voices(*entries: tuple[str, Literal["female", "male"]]) -> tuple[Voice, ...]:
    return tuple(Voice(id=name.lower(), name=name, gender=gender) for name, gender in entries)


@dataclass(frozen=True, slots=True)
class TtsModelProfile:
    model_id: str
    license: str
    # Language code → named voices the model was trained with. An empty tuple means the
    # language is supported but has no named speaker (a described voice is used).
    languages: dict[str, tuple[Voice, ...]]


# Only languages the model's publisher lists as officially supported appear here, so the
# API never offers a language the model cannot speak.
INDIC_PARLER = TtsModelProfile(
    model_id="ai4bharat/indic-parler-tts",
    license="Apache-2.0",
    languages={
        "en": _voices(("Mary", "female"), ("Thoma", "male")),
        "hi": _voices(("Divya", "female"), ("Rohit", "male")),
        "te": _voices(("Lalitha", "female"), ("Prakash", "male")),
        "ta": _voices(("Jaya", "female"), ("Kavitha", "female")),
        "kn": _voices(("Anu", "female"), ("Suresh", "male")),
        "ml": _voices(("Anjali", "female"), ("Harish", "male")),
        "bn": _voices(("Aditi", "female"), ("Arjun", "male")),
        "mr": _voices(("Sunita", "female"), ("Sanjay", "male")),
        "gu": _voices(("Neha", "female"), ("Yash", "male")),
        "or": _voices(("Debjani", "female"), ("Manas", "male")),
        "as": _voices(("Sita", "female"), ("Amit", "male")),
        "ne": _voices(("Amrita", "female")),
        "sa": _voices(("Aryan", "male")),
        "ur": (),
        "sd": (),
    },
)

PARLER_MINI_V1 = TtsModelProfile(
    model_id="parler-tts/parler-tts-mini-v1",
    license="Apache-2.0",
    languages={"en": _voices(("Laura", "female"), ("Jon", "male"))},
)

_PROFILES = {profile.model_id: profile for profile in (INDIC_PARLER, PARLER_MINI_V1)}


def get_profile(model_id: str) -> TtsModelProfile:
    profile = _PROFILES.get(model_id)
    if profile is None:
        logger.error(
            "no language profile for this TTS model; no languages will be offered",
            extra={"tts_model": model_id, "known_models": sorted(_PROFILES)},
        )
        return TtsModelProfile(model_id=model_id, license="unknown", languages={})
    return profile


def build_description(voice: Voice | None, gender: str, speed: Speed) -> str:
    """Parler-TTS takes the voice as a sentence; this writes it in the wording it was trained on."""
    pace = {"slow": "a slow", "normal": "a moderate", "fast": "a fast"}[speed]
    who = f"{voice.name}'s voice is" if voice else f"A {gender} speaker's voice is"
    return (
        f"{who} clear and expressive, with {pace} speed and a moderate pitch. "
        "The recording is of very high quality, with the speaker's voice sounding clear and "
        "very close up, with no background noise."
    )


class SpeechSynthesizer(Protocol):
    """What the TTS pipeline needs from a synthesis engine."""

    model_name: str

    @property
    def loaded(self) -> bool: ...
    @property
    def device(self) -> str: ...
    def load(self) -> None: ...
    def languages(self) -> dict[str, tuple[Voice, ...]]: ...
    def synthesize(
        self, text: str, language: str, voice: Voice | None, speed: Speed
    ) -> tuple[np.ndarray, int]: ...


class ParlerSynthesizer:
    """One model per process; requests generate one at a time so memory stays bounded."""

    def __init__(self, settings: Settings, registry: ModelRegistry) -> None:
        self._settings = settings
        self._registry = registry
        self._profile = get_profile(settings.tts_model)
        self.model_name = settings.tts_model
        self._key = f"tts:{settings.tts_model}"
        self._lock = threading.Lock()
        self._device = "cpu"

    @property
    def loaded(self) -> bool:
        return self._registry.is_loaded(self._key)

    @property
    def device(self) -> str:
        return self._device

    def languages(self) -> dict[str, tuple[Voice, ...]]:
        return self._profile.languages

    def _create(self) -> tuple[Any, Any, Any, str]:
        try:
            import torch
            from parler_tts import ParlerTTSForConditionalGeneration
            from transformers import AutoTokenizer
        except ImportError as exc:
            raise ModelUnavailableError(
                "The speech synthesis libraries are not installed on the server. "
                "Run: pip install -r requirements-tts.txt"
            ) from exc
        model_id = self._settings.tts_model
        try:
            device = "cpu"
            if self._settings.tts_device != "cpu" and torch.cuda.is_available():
                device = "cuda"
            model = ParlerTTSForConditionalGeneration.from_pretrained(
                model_id, torch_dtype=torch.float16 if device == "cuda" else torch.float32
            ).to(device)
            model.eval()
            prompt_tokenizer = AutoTokenizer.from_pretrained(model_id)
            # The voice description uses the text encoder's own tokenizer.
            description_tokenizer = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
            return model, prompt_tokenizer, description_tokenizer, device
        except Exception as exc:  # noqa: BLE001 - download, auth and memory errors end here
            logger.exception("could not load the TTS model")
            hint = ""
            if "gated" in str(exc).lower() or "401" in str(exc) or "403" in str(exc):
                hint = " Accept the model's terms on Hugging Face and set HF_TOKEN on the server."
            raise ModelUnavailableError(
                f'The speech synthesis model "{model_id}" could not be loaded.{hint}',
                details={"model": model_id, "reason": str(exc)[:300]},
            ) from exc

    def _bundle(self) -> tuple[Any, Any, Any, str]:
        bundle = self._registry.get_or_load(self._key, self._create)
        self._device = bundle[3]
        return bundle

    def load(self) -> None:
        self._bundle()

    def synthesize(
        self, text: str, language: str, voice: Voice | None, speed: Speed
    ) -> tuple[np.ndarray, int]:
        """Speaks one chunk of text. Returns mono float32 samples and the sample rate.

        The model recognises the language from the text itself, so ``language`` is unused here.
        """
        import torch

        model, prompt_tokenizer, description_tokenizer, device = self._bundle()
        description = build_description(voice, voice.gender if voice else "female", speed)
        with self._lock, torch.inference_mode():
            described = description_tokenizer(description, return_tensors="pt").to(device)
            prompt = prompt_tokenizer(text, return_tensors="pt").to(device)
            generated = model.generate(
                input_ids=described.input_ids,
                attention_mask=described.attention_mask,
                prompt_input_ids=prompt.input_ids,
                prompt_attention_mask=prompt.attention_mask,
            )
            audio = generated.to(torch.float32).cpu().numpy().squeeze()
            if device == "cuda":
                torch.cuda.empty_cache()
        return np.atleast_1d(audio).astype(np.float32, copy=False), int(model.config.sampling_rate)


# MMS-TTS publishes one model per language: facebook/mms-tts-<code>. Only languages whose model
# exists and takes the native script directly (no romanization step) are listed.
MMS_MODELS: dict[str, str] = {
    "en": "eng", "hi": "hin", "te": "tel", "ta": "tam", "kn": "kan", "ml": "mal",
    "bn": "ben", "mr": "mar", "gu": "guj", "pa": "pan", "or": "ory", "as": "asm",
    "ur": "urd-script_arabic", "es": "spa", "fr": "fra", "de": "deu", "pt": "por",
    "ru": "rus", "ar": "ara", "tr": "tur", "vi": "vie", "id": "ind", "nl": "nld",
}
_MMS_RATE = {"slow": 0.85, "normal": 1.0, "fast": 1.15}


class MmsSynthesizer:
    """Meta MMS-TTS (VITS). Each language's model (~145 MB) loads on first use and is then reused."""

    def __init__(self, settings: Settings, registry: ModelRegistry) -> None:
        self._settings = settings
        self._registry = registry
        self.model_name = "facebook/mms-tts"
        self._lock = threading.Lock()
        self._device = "cpu"
        self._keys: set[str] = set()

    @property
    def loaded(self) -> bool:
        return any(self._registry.is_loaded(key) for key in self._keys)

    @property
    def device(self) -> str:
        return self._device

    def languages(self) -> dict[str, tuple[Voice, ...]]:
        # One voice per language, so there are no named voices to choose from.
        return {code: () for code in MMS_MODELS if code in LANGUAGES}

    def _bundle(self, language: str) -> tuple[Any, Any, str]:
        model_id = f"facebook/mms-tts-{MMS_MODELS[language]}"
        key = f"tts:{model_id}"
        self._keys.add(key)

        def create() -> tuple[Any, Any, str]:
            try:
                import torch
                from transformers import AutoTokenizer, VitsModel
            except ImportError as exc:
                raise ModelUnavailableError(
                    "The speech synthesis libraries (torch, transformers) are not installed on the server."
                ) from exc
            try:
                device = "cpu"
                if self._settings.tts_device != "cpu" and torch.cuda.is_available():
                    device = "cuda"
                model = VitsModel.from_pretrained(model_id).to(device)
                model.eval()
                return model, AutoTokenizer.from_pretrained(model_id), device
            except Exception as exc:  # noqa: BLE001 - download and memory errors end here
                logger.exception("could not load the TTS model")
                raise ModelUnavailableError(
                    f'The speech synthesis model "{model_id}" could not be loaded.',
                    details={"model": model_id, "reason": str(exc)[:300]},
                ) from exc

        bundle = self._registry.get_or_load(key, create)
        self._device = bundle[2]
        return bundle

    def load(self) -> None:
        self._bundle("en")

    def synthesize(
        self, text: str, language: str, voice: Voice | None, speed: Speed
    ) -> tuple[np.ndarray, int]:
        import torch

        model, tokenizer, device = self._bundle(language)
        with self._lock, torch.inference_mode():
            inputs = tokenizer(text, return_tensors="pt").to(device)
            if inputs.input_ids.shape[-1] < 2:
                # Nothing in this chunk is in the model's alphabet (for example only digits or symbols).
                return np.zeros(0, dtype=np.float32), int(model.config.sampling_rate)
            model.speaking_rate = _MMS_RATE[speed]
            # A fixed seed keeps the voice's rhythm consistent between chunks and requests.
            torch.manual_seed(0)
            waveform = model(**inputs).waveform
            audio = waveform.to(torch.float32).cpu().numpy().squeeze()
        return np.atleast_1d(audio).astype(np.float32, copy=False), int(model.config.sampling_rate)


def build_synthesizer(settings: Settings, registry: ModelRegistry) -> SpeechSynthesizer:
    if settings.tts_engine == "parler":
        return ParlerSynthesizer(settings, registry)
    return MmsSynthesizer(settings, registry)
