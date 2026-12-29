"""Domain exception hierarchy for DineIQ backend modules."""

from __future__ import annotations


class DineIQError(Exception):
    """Base exception for all DineIQ application errors."""


class PolicyError(DineIQError, ValueError):
    """Raised when policy.json violates schema or domain constraints."""


class ArtifactError(DineIQError):
    """Raised when a verified build artifact is missing, incomplete, or corrupted."""


class DataValidationError(DineIQError, ValueError):
    """Raised when source dataset validation cannot proceed."""
