"""TranslationService: decides whether to translate, and does it."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.engines.translator import TranslationRouter
from app.errors import AppError
from app.languages import Language, get_language

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TranslationOutcome:
    # translated | skipped_same_language | not_requested | unavailable
    status: str
    text: str | None = None
    model: str | None = None
    message: str | None = None


class TranslationService:
    def __init__(self, router: TranslationRouter) -> None:
        self._router = router

    @property
    def engine_names(self) -> list[str]:
        return self._router.engine_names

    @property
    def loaded(self) -> bool:
        return self._router.loaded

    def target_codes(self) -> set[str]:
        """Languages text can be translated into with the installed engines."""
        return self._router.target_codes()

    def can_translate(self, source: str, target: str) -> bool:
        return self._router.pick(source, target) is not None

    def translate(self, text: str, source: str, target: Language | None) -> TranslationOutcome:
        """Translates when it is needed and possible; otherwise says why not.

        A failed translation does not raise: the caller still has a transcript worth returning.
        """
        if target is None:
            return TranslationOutcome("not_requested")
        if target.code == source:
            # Never translate a language into itself.
            return TranslationOutcome("skipped_same_language")
        if not self.can_translate(source, target.code):
            src = get_language(source)
            return TranslationOutcome(
                "unavailable",
                message=f"Translation from {src.name if src else source.upper()} to {target.name} "
                "is not available with the installed translation models.",
            )
        try:
            result = self._router.translate_text(text, source, target.code)
        except AppError as exc:
            logger.warning("translation failed", extra={"error_code": exc.code, "error": exc.message})
            return TranslationOutcome("unavailable", message=exc.message)
        return TranslationOutcome("translated", text=result.text, model=result.model)
