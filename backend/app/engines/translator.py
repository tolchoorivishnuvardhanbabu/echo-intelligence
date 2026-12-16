"""Neural machine translation: IndicTrans2, M2M-100 and NLLB-200 behind one interface, plus a router."""

from __future__ import annotations

import logging
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.config import Settings
from app.engines.text_utils import (
    align_terminal_punctuation,
    join_sentences,
    restore_numbers,
    split_sentences,
)
from app.errors import ModelUnavailableError, UnsupportedLanguageError
from app.languages import LANGUAGES, get_language
from app.model_registry import ModelRegistry

logger = logging.getLogger(__name__)


def _torch_device(preference: str) -> str:
    import torch

    if preference == "cpu":
        return "cpu"
    return "cuda" if torch.cuda.is_available() else "cpu"


class Translator(ABC):
    """A translation engine. Works on lists of sentences in canonical language codes."""

    name: str

    @abstractmethod
    def supports(self, source: str, target: str) -> bool: ...

    @abstractmethod
    def model_for(self, source: str, target: str) -> str: ...

    @abstractmethod
    def translate(self, sentences: list[str], source: str, target: str) -> list[str]: ...

    @abstractmethod
    def load(self, source: str, target: str) -> None: ...

    @property
    @abstractmethod
    def loaded(self) -> bool: ...

    def target_codes(self) -> set[str]:
        return {code for code in LANGUAGES if any(self.supports(src, code) for src in LANGUAGES)}


class _HfSeq2SeqBase(Translator):
    """Shared loading and batching for Hugging Face sequence-to-sequence models."""

    def __init__(self, settings: Settings, registry: ModelRegistry) -> None:
        self._settings = settings
        self._registry = registry
        # Tokenizer language state and generation are not thread-safe; one batch at a time.
        self._lock = threading.Lock()
        self._keys: set[str] = set()

    @property
    def loaded(self) -> bool:
        return any(self._registry.is_loaded(key) for key in self._keys)

    def _load_bundle(self, model_id: str, *, trust_remote_code: bool) -> tuple[Any, Any, str]:
        key = f"{self.name}:{model_id}"
        self._keys.add(key)

        def create() -> tuple[Any, Any, str]:
            try:
                import torch
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            except ImportError as exc:
                raise ModelUnavailableError(
                    "The translation libraries (torch, transformers) are not installed on the server."
                ) from exc
            try:
                device = _torch_device(self._settings.translation_device)
                tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=trust_remote_code)
                model = AutoModelForSeq2SeqLM.from_pretrained(
                    model_id,
                    trust_remote_code=trust_remote_code,
                    torch_dtype=torch.float16 if device == "cuda" else torch.float32,
                )
                model.to(device)
                model.eval()
                return tokenizer, model, device
            except Exception as exc:  # noqa: BLE001 - download, auth and memory errors end here
                logger.exception("could not load the translation model")
                raise ModelUnavailableError(
                    f'The translation model "{model_id}" could not be loaded: {exc}',
                    details={"model": model_id},
                ) from exc

        return self._registry.get_or_load(key, create)

    def _batches(self, sentences: list[str]) -> list[list[str]]:
        size = self._settings.translation_batch_size
        return [sentences[i : i + size] for i in range(0, len(sentences), size)]


class M2m100Translator(_HfSeq2SeqBase):
    """M2M-100 (Meta). 100 languages, one model for every pair. Licence: MIT."""

    name = "m2m100"

    def supports(self, source: str, target: str) -> bool:
        src, tgt = get_language(source), get_language(target)
        return bool(src and tgt and src.m2m100 and tgt.m2m100 and source != target)

    def model_for(self, source: str, target: str) -> str:
        return self._settings.m2m100_model

    def load(self, source: str, target: str) -> None:
        self._load_bundle(self._settings.m2m100_model, trust_remote_code=False)

    def translate(self, sentences: list[str], source: str, target: str) -> list[str]:
        import torch

        tokenizer, model, device = self._load_bundle(self._settings.m2m100_model, trust_remote_code=False)
        target_id = tokenizer.get_lang_id(target)
        output: list[str] = []
        with self._lock, torch.inference_mode():
            tokenizer.src_lang = source
            for batch in self._batches(sentences):
                inputs = tokenizer(
                    batch, return_tensors="pt", padding=True, truncation=True,
                    max_length=self._settings.translation_max_tokens,
                ).to(device)
                generated = model.generate(
                    **inputs,
                    forced_bos_token_id=target_id,
                    num_beams=self._settings.translation_beam_size,
                    max_new_tokens=self._settings.translation_max_tokens,
                )
                output.extend(tokenizer.batch_decode(generated, skip_special_tokens=True))
        return output


class NllbTranslator(_HfSeq2SeqBase):
    """NLLB-200 (Meta). 200 languages, one model. Licence: CC-BY-NC 4.0 — non-commercial only."""

    name = "nllb"

    def supports(self, source: str, target: str) -> bool:
        return source in LANGUAGES and target in LANGUAGES and source != target

    def model_for(self, source: str, target: str) -> str:
        return self._settings.nllb_model

    def load(self, source: str, target: str) -> None:
        self._load_bundle(self._settings.nllb_model, trust_remote_code=False)

    def translate(self, sentences: list[str], source: str, target: str) -> list[str]:
        import torch

        tokenizer, model, device = self._load_bundle(self._settings.nllb_model, trust_remote_code=False)
        source_code = LANGUAGES[source].flores
        target_id = tokenizer.convert_tokens_to_ids(LANGUAGES[target].flores)
        output: list[str] = []
        with self._lock, torch.inference_mode():
            tokenizer.src_lang = source_code
            for batch in self._batches(sentences):
                inputs = tokenizer(
                    batch, return_tensors="pt", padding=True, truncation=True,
                    max_length=self._settings.translation_max_tokens,
                ).to(device)
                generated = model.generate(
                    **inputs,
                    forced_bos_token_id=target_id,
                    num_beams=self._settings.translation_beam_size,
                    max_new_tokens=self._settings.translation_max_tokens,
                )
                output.extend(tokenizer.batch_decode(generated, skip_special_tokens=True))
        return output


class IndicTrans2Translator(_HfSeq2SeqBase):
    """IndicTrans2 (AI4Bharat). English and 22 Indian languages. Licence: MIT.

    Uses three models: English→Indic, Indic→English and Indic→Indic. Needs the
    IndicTransToolkit package and access to the (gated) models on Hugging Face.
    """

    name = "indictrans2"

    def __init__(self, settings: Settings, registry: ModelRegistry) -> None:
        super().__init__(settings, registry)
        self._processor: Any = None

    def supports(self, source: str, target: str) -> bool:
        src, tgt = get_language(source), get_language(target)
        return bool(src and tgt and src.indic and tgt.indic and source != target)

    def model_for(self, source: str, target: str) -> str:
        if source == "en":
            return self._settings.indictrans2_en_indic_model
        if target == "en":
            return self._settings.indictrans2_indic_en_model
        return self._settings.indictrans2_indic_indic_model

    def _get_processor(self) -> Any:
        if self._processor is None:
            try:
                try:
                    from IndicTransToolkit.processor import IndicProcessor
                except ImportError:
                    from IndicTransToolkit import IndicProcessor
            except ImportError as exc:
                raise ModelUnavailableError(
                    "IndicTrans2 needs the IndicTransToolkit package: pip install -r requirements-indictrans2.txt"
                ) from exc
            self._processor = IndicProcessor(inference=True)
        return self._processor

    def load(self, source: str, target: str) -> None:
        self._get_processor()
        self._load_bundle(self.model_for(source, target), trust_remote_code=True)

    def translate(self, sentences: list[str], source: str, target: str) -> list[str]:
        import torch

        processor = self._get_processor()
        tokenizer, model, device = self._load_bundle(self.model_for(source, target), trust_remote_code=True)
        source_code, target_code = LANGUAGES[source].flores, LANGUAGES[target].flores
        output: list[str] = []
        with self._lock, torch.inference_mode():
            for batch in self._batches(sentences):
                prepared = processor.preprocess_batch(batch, src_lang=source_code, tgt_lang=target_code)
                inputs = tokenizer(
                    prepared, return_tensors="pt", padding="longest", truncation=True,
                    max_length=self._settings.translation_max_tokens, return_attention_mask=True,
                ).to(device)
                generated = model.generate(
                    **inputs,
                    use_cache=True,
                    min_length=0,
                    num_beams=self._settings.translation_beam_size,
                    num_return_sequences=1,
                    max_length=self._settings.translation_max_tokens,
                )
                decoded = tokenizer.batch_decode(
                    generated, skip_special_tokens=True, clean_up_tokenization_spaces=True
                )
                output.extend(processor.postprocess_batch(decoded, lang=target_code))
        return output


@dataclass(frozen=True, slots=True)
class TranslationResult:
    text: str
    engine: str
    model: str


class TranslationRouter:
    """Chooses the engine for a language pair and translates whole transcripts."""

    def __init__(self, translators: list[Translator]) -> None:
        # Earlier entries win when several engines cover the same pair.
        self._translators = translators

    @property
    def enabled(self) -> bool:
        return bool(self._translators)

    @property
    def engine_names(self) -> list[str]:
        return [translator.name for translator in self._translators]

    @property
    def loaded(self) -> bool:
        return any(translator.loaded for translator in self._translators)

    def pick(self, source: str, target: str) -> Translator | None:
        for translator in self._translators:
            if translator.supports(source, target):
                return translator
        return None

    def target_codes(self) -> set[str]:
        codes: set[str] = set()
        for translator in self._translators:
            codes |= translator.target_codes()
        return codes

    def translate_text(self, text: str, source: str, target: str) -> TranslationResult:
        """Translates sentence by sentence so structure, line breaks and figures survive."""
        translator = self.pick(source, target)
        if translator is None:
            src = get_language(source)
            tgt = get_language(target)
            raise UnsupportedLanguageError(
                f"Translation from {src.name if src else source} to {tgt.name if tgt else target} is not available.",
                details={"source_language": source, "target_language": target},
            )
        lines = text.split("\n")
        per_line = [split_sentences(line) for line in lines]
        flat = [sentence for sentences in per_line for sentence in sentences]
        translated = translator.translate(flat, source, target) if flat else []
        if len(translated) != len(flat):
            raise ModelUnavailableError("The translation model returned an unexpected result.")
        fixed = [
            align_terminal_punctuation(original, restore_numbers(original, result.strip()), target)
            for original, result in zip(flat, translated)
        ]
        out_lines: list[str] = []
        cursor = 0
        for sentences in per_line:
            out_lines.append(join_sentences(fixed[cursor : cursor + len(sentences)], target))
            cursor += len(sentences)
        return TranslationResult(
            text="\n".join(out_lines).strip(),
            engine=translator.name,
            model=translator.model_for(source, target),
        )


def build_translation_router(settings: Settings, registry: ModelRegistry) -> TranslationRouter:
    engine = settings.translation_engine
    if engine == "none":
        return TranslationRouter([])
    if engine == "indictrans2":
        return TranslationRouter([IndicTrans2Translator(settings, registry)])
    if engine == "m2m100":
        return TranslationRouter([M2m100Translator(settings, registry)])
    if engine == "nllb":
        logger.info("NLLB-200 is licensed CC-BY-NC 4.0: research and non-commercial use only")
        return TranslationRouter([NllbTranslator(settings, registry)])
    # commercial: best quality for Indian languages first, broad coverage second.
    return TranslationRouter([IndicTrans2Translator(settings, registry), M2m100Translator(settings, registry)])
