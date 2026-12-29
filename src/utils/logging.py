"""Standardized logging configuration for DineIQ pipelines and scripts."""

from __future__ import annotations

import logging
from pathlib import Path

from config.paths import LOGS_DIR
from config.settings import DEFAULT_LOG_LEVEL

_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def get_logger(name: str, *, log_to_file: bool = False, level: str = DEFAULT_LOG_LEVEL) -> logging.Logger:
    """Return a configured logger without duplicate handlers or import-time side effects."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(_FORMAT))
        logger.addHandler(handler)
        if log_to_file:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(Path(LOGS_DIR) / "dineiq.log", encoding="utf-8")
            file_handler.setFormatter(logging.Formatter(_FORMAT))
            logger.addHandler(file_handler)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logger
