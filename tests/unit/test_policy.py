"""Policy validation tests (AGENTS.md rule 5)."""

from __future__ import annotations

import copy

import pytest

from src.analytics.policy import PolicyError, validate_policy


def test_default_policy_valid(policy: dict) -> None:
    validated = validate_policy(policy)
    assert validated["version"] == "1.0-proposed"
    assert sum(validated["weights"].values()) == pytest.approx(1.0, abs=1e-12)


def test_rejects_unknown_top_level_key(policy: dict) -> None:
    bad = copy.deepcopy(policy)
    bad["unexpected_param"] = 123
    with pytest.raises(PolicyError, match="Unknown policy key"):
        validate_policy(bad)


def test_rejects_unknown_weight_key(policy: dict) -> None:
    bad = copy.deepcopy(policy)
    bad["weights"]["extra"] = 0.0
    with pytest.raises(PolicyError, match="Unknown policy.weights key"):
        validate_policy(bad)


def test_rejects_negative_weight(policy: dict) -> None:
    bad = copy.deepcopy(policy)
    bad["weights"]["growth"] = -0.10
    bad["weights"]["cost"] = 0.65
    with pytest.raises(PolicyError, match="non-negative"):
        validate_policy(bad)


def test_rejects_weights_not_summing_to_one(policy: dict) -> None:
    bad = copy.deepcopy(policy)
    bad["weights"]["growth"] = 0.35
    with pytest.raises(PolicyError, match="sum to 1.0"):
        validate_policy(bad)


def test_rejects_invalid_threshold_order(policy: dict) -> None:
    bad = copy.deepcopy(policy)
    bad["hold_below"] = 85
    with pytest.raises(PolicyError, match="hold_below < expand_min"):
        validate_policy(bad)
