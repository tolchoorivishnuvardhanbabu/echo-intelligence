from app.device import resolve_compute_type, select_whisper_model
from app.engines.text_utils import align_terminal_punctuation, restore_numbers, split_sentences, to_ascii_digits
from app.engines.translator import TranslationRouter
from app.engines.tts_text import chunk_text, has_speakable_content, normalize_tts_text
from app.languages import get_language
from app.services.translation_service import TranslationService
from tests.conftest import FakeTranslator


def test_split_sentences_handles_several_scripts() -> None:
    assert split_sentences("Hello there. How are you? Fine!") == ["Hello there.", "How are you?", "Fine!"]
    assert split_sentences("नमस्ते दुनिया। आप कैसे हैं?") == ["नमस्ते दुनिया।", "आप कैसे हैं?"]


def test_long_sentence_is_split_within_limit_without_losing_words() -> None:
    sentence = ", ".join(f"clause number {i} keeps going" for i in range(30)) + "."
    parts = split_sentences(sentence, max_chars=100)
    assert all(len(part) <= 100 for part in parts)
    assert " ".join(parts).replace(" ", "") == sentence.replace(" ", "")


def test_digits_of_other_scripts_are_normalized() -> None:
    assert to_ascii_digits("२५ और ౧౦") == "25 और 10"


def test_restore_numbers_puts_source_figures_back() -> None:
    assert restore_numbers("The total is 1,250.", "कुल 1250 है।") == "कुल 1,250 है।"
    # Same figures in a different order are left alone.
    assert restore_numbers("Call 100 or 108.", "108 या 100 पर कॉल करें।") == "108 या 100 पर कॉल करें।"
    # A different count of numbers is left alone rather than guessed at.
    assert restore_numbers("I have 3 cats.", "मेरे पास तीन बिल्लियाँ हैं।") == "मेरे पास तीन बिल्लियाँ हैं।"


def test_terminal_punctuation_is_kept() -> None:
    assert align_terminal_punctuation("How are you?", "आप कैसे हैं", "hi") == "आप कैसे हैं?"
    assert align_terminal_punctuation("I am fine.", "मैं ठीक हूँ", "hi") == "मैं ठीक हूँ।"
    assert align_terminal_punctuation("I am fine.", "నేను బాగున్నాను", "te") == "నేను బాగున్నాను."
    assert align_terminal_punctuation("I am fine.", "मैं ठीक हूँ।", "hi") == "मैं ठीक हूँ।"


def test_same_language_is_never_translated() -> None:
    translator = FakeTranslator()
    service = TranslationService(TranslationRouter([translator]))
    outcome = service.translate("नमस्ते।", "hi", get_language("hi"))
    assert outcome.status == "skipped_same_language" and outcome.text is None
    assert translator.calls == []


def test_translation_not_requested_and_unavailable_pair() -> None:
    translator = FakeTranslator()
    service = TranslationService(TranslationRouter([translator]))
    assert service.translate("Hello.", "en", None).status == "not_requested"
    outcome = service.translate("Hello.", "en", get_language("ta"))
    assert outcome.status == "unavailable" and "Tamil" in (outcome.message or "")
    assert translator.calls == []


def test_translation_goes_sentence_by_sentence_and_keeps_lines() -> None:
    translator = FakeTranslator()
    service = TranslationService(TranslationRouter([translator]))
    outcome = service.translate("Hello there. How are you?\nSecond line.", "en", get_language("hi"))
    assert outcome.status == "translated" and outcome.model == "fake-mt-model"
    assert translator.calls[0][0] == ["Hello there.", "How are you?", "Second line."]
    assert outcome.text == "<hi> Hello there. <hi> How are you?\n<hi> Second line."


def test_router_prefers_the_first_engine_that_supports_the_pair() -> None:
    first, second = FakeTranslator(), FakeTranslator()
    router = TranslationRouter([first, second])
    assert router.pick("en", "hi") is first
    assert router.pick("en", "ta") is None
    assert router.target_codes() == {"en", "hi", "te"}


def test_tts_text_is_cleaned_but_paragraphs_survive() -> None:
    assert normalize_tts_text("  Hello\t world \r\n\r\n\r\n Second\x00 para  ") == "Hello world\n\nSecond para"
    assert not has_speakable_content("... !!! ---")
    assert has_speakable_content("नमस्ते")


def test_chunks_respect_limit_and_keep_all_text() -> None:
    text = normalize_tts_text(("This is a sentence that is fairly long. " * 12) + "\n\n" + "Short one. Another.")
    chunks = chunk_text(text, 120)
    assert len(chunks) > 3 and all(len(chunk.text) <= 120 for chunk in chunks)
    assert chunks[-1].ends_paragraph and sum(chunk.ends_paragraph for chunk in chunks) == 2
    assert " ".join(c.text for c in chunks).split() == text.split()


def test_model_size_follows_available_memory() -> None:
    assert select_whisper_model("cuda", 24, 64, 16) == "large-v3"
    assert select_whisper_model("cuda", 8, 32, 8) == "large-v3-turbo"
    assert select_whisper_model("cuda", 4, 16, 8) == "small"
    assert select_whisper_model("cpu", None, 32, 8) == "medium"
    assert select_whisper_model("cpu", None, 8, 4) == "small"
    assert select_whisper_model("cpu", None, 4, 2) == "base"
    assert select_whisper_model("cpu", None, 2, 2) == "tiny"
    assert resolve_compute_type("cuda", "auto") == "float16"
    assert resolve_compute_type("cpu", "auto") == "int8"
    assert resolve_compute_type("cpu", "float32") == "float32"
