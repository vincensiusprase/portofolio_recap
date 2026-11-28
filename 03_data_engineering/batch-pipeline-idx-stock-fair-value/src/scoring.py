"""Fundamental scoring helpers used by the stock valuation pipeline."""

import math
from collections.abc import Mapping
from typing import Any

from src.config import (
    CONSUMER_SECTORS,
    EV_EBITDA_SCORE_SKALA,
    EV_EBITDA_SCORE_SKALA_DEFAULT,
    SCORING_CONFIG,
)


def _as_finite_number(value: Any) -> float | None:
    """Return a finite float, or None when the input is missing/invalid."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _score_from_scale(value: float, scale: list[tuple]) -> int | None:
    for lower, upper, score in scale:
        if (lower is None or value >= lower) and (upper is None or value < upper):
            return score
    return None


def _applies_to_stock_type(configured_type: Any, stock_type: str) -> bool:
    if isinstance(configured_type, list):
        return stock_type in configured_type
    return configured_type == stock_type


def calc_fundamental_score(
    data: Mapping[str, Any], stock_type: str, sector: str = ""
) -> tuple[float, dict[str, dict[str, Any]]]:
    """Calculate a weighted 0–100 score and the per-metric breakdown.

    Missing metrics are omitted and the remaining weights are normalized so
    incomplete financial statements do not automatically score as zero.
    """
    if stock_type not in {"umum", "bank", "karya"}:
        raise ValueError(f"Unknown stock type: {stock_type}")

    components: dict[str, dict[str, Any]] = {}
    weighted_total = 0.0
    available_weight = 0.0

    for item in SCORING_CONFIG:
        metric_type = item["tipe"]
        is_consumer_metric = metric_type == "consumer"
        if is_consumer_metric:
            if sector not in CONSUMER_SECTORS or stock_type == "bank":
                continue
        elif not _applies_to_stock_type(metric_type, stock_type):
            continue

        weight = float(item["bobot_bank"] if stock_type == "bank" else item["bobot_umum"])
        if weight <= 0:
            continue

        raw = _as_finite_number(data.get(item["rasio"]))
        if raw is None:
            score = None
        elif item["rasio"] == "EV_EBITDA_score_input":
            scale = EV_EBITDA_SCORE_SKALA.get(sector, EV_EBITDA_SCORE_SKALA_DEFAULT)
            score = _score_from_scale(raw, scale)
        else:
            score = _score_from_scale(raw, item["skala"])

        contribution = (score * weight * 20.0) if score is not None else 0.0
        components[item["label"]] = {
            "kategori": item["kategori"],
            "raw": raw,
            "skor_1to5": score,
            "bobot": weight,
            "kontribusi": contribution,
        }

        if score is not None:
            weighted_total += score * weight
            available_weight += weight

    final_score = (weighted_total / available_weight) * 20.0 if available_weight else math.nan
    return final_score, components


def score_label(score: Any) -> str:
    """Map a 0–100 fundamental score to a readable Indonesian label."""
    value = _as_finite_number(score)
    if value is None:
        return "N/A"
    if value >= 80:
        return "Sangat Baik"
    if value >= 60:
        return "Baik"
    if value >= 40:
        return "Cukup"
    if value >= 20:
        return "Kurang"
    return "Sangat Kurang"
