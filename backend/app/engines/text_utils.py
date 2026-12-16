"""Text helpers used around translation: sentence splitting and fidelity checks."""

from __future__ import annotations

import re
import unicodedata

# Sentence-final marks across the supported scripts.
_TERMINALS = ".!?।॥。！？؟۔"
_SENTENCE_BOUNDARY = re.compile(rf"(?<=[{re.escape(_TERMINALS)}])[\"'”’)\]]*\s+")
_CJK_BOUNDARY = re.compile(r"(?<=[。！？])")
_NUMBER = re.compile(r"\d+(?:[.,:/\-]\d+)*")
_CLOSERS = "\"'”’)]»"

_DANDA_LANGUAGES = {"hi", "bn", "pa", "or", "as", "ne", "sa"}
_ARABIC_SCRIPT = {"ur", "ar", "fa", "sd"}
_CJK = {"zh", "ja"}


def _split_long(sentence: str, max_chars: int) -> list[str]:
    """Breaks an over-long sentence at clause marks, then at spaces."""
    if len(sentence) <= max_chars:
        return [sentence]
    parts: list[str] = []
    current = ""
    for piece in re.split(r"(?<=[,;:،、，；])\s*", sentence):
        if current and len(current) + len(piece) + 1 > max_chars:
            parts.append(current.strip())
            current = piece
        else:
            current = f"{current} {piece}".strip() if current else piece
    if current:
        parts.append(current.strip())
    result: list[str] = []
    for part in parts:
        while len(part) > max_chars:
            cut = part.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            result.append(part[:cut].strip())
            part = part[cut:].strip()
        if part:
            result.append(part)
    return result


def split_sentences(text: str, max_chars: int = 400) -> list[str]:
    """Splits one paragraph into sentences so each is translated as a unit."""
    sentences: list[str] = []
    for chunk in _SENTENCE_BOUNDARY.split(text.strip()):
        for sentence in _CJK_BOUNDARY.split(chunk):
            sentence = sentence.strip()
            if sentence:
                sentences.extend(_split_long(sentence, max_chars))
    return sentences


def to_ascii_digits(text: str) -> str:
    """Replaces digits of any script (०१२, ౦౧౨, ٠١٢ …) with 0-9, keeping the length."""
    return "".join(
        str(unicodedata.digit(char)) if char.isdigit() and not char.isascii() else char
        for char in text
    )


def extract_numbers(text: str) -> list[str]:
    return _NUMBER.findall(to_ascii_digits(text))


def restore_numbers(source: str, translated: str) -> str:
    """Keeps figures exact.

    Translation models sometimes alter a number (1,250 → 1250 or 1.250, or a wrong digit).
    When source and translation hold the same count of numbers but different values, the
    source figures are put back in order. If the counts differ, the text is left alone.
    """
    source_numbers = extract_numbers(source)
    if not source_numbers:
        return translated
    normalized = to_ascii_digits(translated)
    matches = list(_NUMBER.finditer(normalized))
    translated_numbers = [match.group() for match in matches]
    if sorted(translated_numbers) == sorted(source_numbers):
        return translated
    if len(translated_numbers) != len(source_numbers):
        return translated
    pieces: list[str] = []
    cursor = 0
    for match, number in zip(matches, source_numbers):
        pieces.append(translated[cursor : match.start()])
        pieces.append(number)
        cursor = match.end()
    pieces.append(translated[cursor:])
    return "".join(pieces)


def _terminal_kind(text: str) -> str | None:
    stripped = text.rstrip().rstrip(_CLOSERS).rstrip()
    if not stripped:
        return None
    last = stripped[-1]
    if last in "?？؟":
        return "question"
    if last in "!！":
        return "exclamation"
    if last in ".।॥。۔":
        return "period"
    return None


def align_terminal_punctuation(source: str, translated: str, target_language: str) -> str:
    """Makes sure a sentence that ended with . ? or ! still ends that way after translation."""
    kind = _terminal_kind(source)
    translated = translated.strip()
    if kind is None or not translated or _terminal_kind(translated) is not None:
        return translated
    if kind == "question":
        mark = "؟" if target_language in _ARABIC_SCRIPT else "？" if target_language in _CJK else "?"
    elif kind == "exclamation":
        mark = "！" if target_language in _CJK else "!"
    elif target_language in _DANDA_LANGUAGES:
        mark = "।"
    elif target_language in _CJK:
        mark = "。"
    elif target_language == "ur":
        mark = "۔"
    else:
        mark = "."
    return translated + mark


def join_sentences(sentences: list[str], language: str) -> str:
    return ("" if language in _CJK else " ").join(s for s in sentences if s)
