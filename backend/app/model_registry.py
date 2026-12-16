"""Loads each model once per process and hands the same instance to every request."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


class ModelRegistry:
    def __init__(self) -> None:
        self._models: dict[str, Any] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def get_or_load(self, key: str, loader: Callable[[], T]) -> T:
        """Returns the cached model, loading it the first time. Safe to call from many threads."""
        model = self._models.get(key)
        if model is not None:
            return model
        with self._guard:
            lock = self._locks.setdefault(key, threading.Lock())
        with lock:
            model = self._models.get(key)
            if model is None:
                started = time.perf_counter()
                logger.info("loading model", extra={"model_key": key})
                model = loader()
                self._models[key] = model
                logger.info(
                    "model loaded",
                    extra={"model_key": key, "load_seconds": round(time.perf_counter() - started, 2)},
                )
        return model

    def is_loaded(self, key: str) -> bool:
        return key in self._models

    def loaded_keys(self) -> list[str]:
        return sorted(self._models)
