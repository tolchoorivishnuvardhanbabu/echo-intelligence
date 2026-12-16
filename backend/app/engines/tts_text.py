"""Text preparation for speech synthesis: cleaning and chunking."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.engines.text_utils import split_sentences

_WHITESPACE = re.compile(r"[ \t\u00a0\u200b\u200c\u200d\ufeff]+")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n+")


def normalize_tts_text(text: str) -> str:
    """Unicode NFC, control characters removed, whitespace tidied; paragraph breaks are kept."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    # Zero-width joiners matter inside Indic words, so only strip them at word edges via the
    # whitespace rule below; other control characters are dropped.
    text = "".join(
        char for char in text
        if char in "\n\u200c\u200d" or unicodedata.category(char) not in ("Cc", "Cf")
    )
    paragraphs = []
    for paragraph in _PARAGRAPH_BREAK.split(text):
        cleaned = re.sub(r"[ \t\u00a0\ufeff]+", " ", paragraph.replace("\n", " ")).strip()
        if cleaned:
            paragraphs.append(cleaned)
    return "\n\n".join(paragraphs)


def has_speakable_content(text: str) -> bool:
    return any(char.isalnum() for char in text)


@dataclass(frozen=True, slots=True)
class TextChunk:
    text: str
    # True when this chunk is the last one of its paragraph (a longer pause follows).
    ends_paragraph: bool


def chunk_text(text: str, max_chars: int) -> list[TextChunk]:
    """Splits text into pieces the model can speak well, always at sentence boundaries.

    Short sentences are grouped up to ``max_chars``; a sentence longer than that is broken
    at commas, then at spaces.
    """
    chunks: list[TextChunk] = []
    for paragraph in text.split("\n\n"):
        current = ""
        pieces: list[str] = []
        for sentence in split_sentences(paragraph, max_chars=max_chars):
            if current and len(current) + 1 + len(sentence) > max_chars:
                pieces.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}" if current else sentence
        if current:
            pieces.append(current)
        for index, piece in enumerate(pieces):
            chunks.append(TextChunk(piece, ends_paragraph=index == len(pieces) - 1))
    return chunks
