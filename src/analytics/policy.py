"""Strict policy configuration loader and validator (policy.json)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from src.utils.exceptions import PolicyError

REQUIRED_KEYS: frozenset[str] = frozenset(
    {
        "version",
        "seed",
        "weights",
        "expand_min",
        "hold_below",
        "exposure_min",
        "margin_floor",
        "min_cohort",
        "min_cluster",
        "max_k",
        "pca_variance",
        "money_abs",
        "money_rel",
        "share_abs",
    }
)

REQUIRED_WEIGHT_KEYS: tuple[str, ...] = (
    "growth",
    "cost",
    "quality",
    "balance",
    "logistics",
)

WEIGHT_SUM_TOL: float = 1e-9



def validate_policy(policy: dict[str, Any]) -> dict[str, Any]:
    """Validate policy dictionary strictly without mutating caller input."""
    if not isinstance(policy, dict):
        raise PolicyError("Policy configuration must be a JSON object.")

    keys = set(policy.keys())
    unknown = sorted(keys - REQUIRED_KEYS)
    if unknown:
        raise PolicyError(f"Unknown policy key(s): {', '.join(unknown)}.")

    missing = sorted(REQUIRED_KEYS - keys)
    if missing:
        raise PolicyError(f"Missing required policy key(s): {', '.join(missing)}.")

    version = policy["version"]
    if not isinstance(version, str) or not version.strip():
        raise PolicyError("policy.version must be a non-empty string.")

    seed = policy["seed"]
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise PolicyError("policy.seed must be a non-negative integer.")

    weights = policy["weights"]
    if not isinstance(weights, dict):
        raise PolicyError("policy.weights must be a JSON object.")

    w_keys = set(weights.keys())
    expected_w = set(REQUIRED_WEIGHT_KEYS)
    unknown_w = sorted(w_keys - expected_w)
    if unknown_w:
        raise PolicyError(f"Unknown policy.weights key(s): {', '.join(unknown_w)}.")
    missing_w = sorted(expected_w - w_keys)
    if missing_w:
        raise PolicyError(f"Missing required policy.weights key(s): {', '.join(missing_w)}.")

    clean_weights: dict[str, float] = {}
    for k in REQUIRED_WEIGHT_KEYS:
        val = weights[k]
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise PolicyError(f"Weight '{k}' must be a finite number.")
        fval = float(val)
        if fval < 0.0:
            raise PolicyError(f"Weight '{k}' must be non-negative (got {fval}).")
        clean_weights[k] = fval

    w_sum = sum(clean_weights.values())
    if not math.isclose(w_sum, 1.0, abs_tol=WEIGHT_SUM_TOL):
        raise PolicyError(
            f"policy.weights must sum to 1.0 (got {w_sum:.12f}, diff={w_sum - 1.0:+.3e})."
        )

    def _num(name: str) -> float:
        v = policy[name]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise PolicyError(f"policy.{name} must be a finite number.")
        return float(v)

    def _int(name: str, minimum: int) -> int:
        v = policy[name]
        if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
            raise PolicyError(f"policy.{name} must be an integer >= {minimum}.")
        return v

    expand_min = _num("expand_min")
    hold_below = _num("hold_below")
    if not (0.0 <= hold_below < expand_min <= 100.0):
        raise PolicyError(
            "Thresholds must satisfy 0 <= hold_below < expand_min <= 100."
        )

    exposure_min = _num("exposure_min")
    if not (0.0 <= exposure_min <= 1.0):
        raise PolicyError("policy.exposure_min must be in [0, 1].")

    margin_floor = _num("margin_floor")
    if not (0.0 <= margin_floor < 1.0):
        raise PolicyError("policy.margin_floor must be in [0, 1).")

    min_cohort = _int("min_cohort", 2)
    min_cluster = _int("min_cluster", 2)
    max_k = _int("max_k", 2)

    pca_variance = _num("pca_variance")
    if not (0.5 <= pca_variance <= 1.0):
        raise PolicyError("policy.pca_variance must be in [0.5, 1.0].")

    money_abs = _num("money_abs")
    money_rel = _num("money_rel")
    share_abs = _num("share_abs")
    if money_abs < 0 or money_rel < 0 or share_abs < 0:
        raise PolicyError("Tolerances money_abs, money_rel, and share_abs must be >= 0.")

    return {
        "version": version.strip(),
        "seed": seed,
        "weights": clean_weights,
        "expand_min": expand_min,
        "hold_below": hold_below,
        "exposure_min": exposure_min,
        "margin_floor": margin_floor,
        "min_cohort": min_cohort,
        "min_cluster": min_cluster,
        "max_k": max_k,
        "pca_variance": pca_variance,
        "money_abs": money_abs,
        "money_rel": money_rel,
        "share_abs": share_abs,
    }


def load_policy(path: str | Path = "policy.json") -> dict[str, Any]:
    """Load and strictly validate a JSON policy file."""
    policy_path = Path(path)
    if not policy_path.is_file():
        raise FileNotFoundError(f"Policy file not found: {policy_path}")
    with policy_path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)
    return validate_policy(raw)
