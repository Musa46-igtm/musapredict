"""Calibration metrics shared by walk-forward evaluation and reporting.

These helpers are deliberately model-agnostic. They consume predictions that were
made before the observed result, so they do not create a false sense of accuracy.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable, Sequence


def multiclass_brier(probabilities: Sequence[float], actual_index: int) -> float:
    return float(sum((p - (1.0 if i == actual_index else 0.0)) ** 2 for i, p in enumerate(probabilities)))


def multiclass_log_loss(probabilities: Sequence[float], actual_index: int) -> float:
    return -math.log(max(float(probabilities[actual_index]), 1e-12))


def binary_brier(probability: float, actual: int) -> float:
    return (float(probability) - int(actual)) ** 2


def reliability_bins(values: Iterable[tuple[float, int]], bins: int = 10) -> list[dict]:
    grouped: dict[int, list[tuple[float, int]]] = defaultdict(list)
    for probability, actual in values:
        p = min(max(float(probability), 0.0), 1.0)
        index = min(int(p * bins), bins - 1)
        grouped[index].append((p, int(actual)))
    result = []
    for index in range(bins):
        rows = grouped.get(index, [])
        if not rows:
            result.append({"bin": index, "lower": round(index / bins, 2), "upper": round((index + 1) / bins, 2), "count": 0, "mean_probability": None, "observed_rate": None})
            continue
        result.append({
            "bin": index,
            "lower": round(index / bins, 2),
            "upper": round((index + 1) / bins, 2),
            "count": len(rows),
            "mean_probability": round(sum(p for p, _ in rows) / len(rows), 4),
            "observed_rate": round(sum(a for _, a in rows) / len(rows), 4),
        })
    return result


def expected_calibration_error(bins: Sequence[dict]) -> float:
    total = sum(int(row.get("count", 0)) for row in bins)
    if not total:
        return 0.0
    return float(sum(
        (int(row["count"]) / total) * abs(float(row["mean_probability"]) - float(row["observed_rate"]))
        for row in bins if row.get("count", 0) and row.get("mean_probability") is not None
    ))


def binary_calibration(values: Iterable[tuple[float, int]], bins: int = 10) -> dict:
    reliability = reliability_bins(values, bins)
    return {"reliability": reliability, "ece": round(expected_calibration_error(reliability), 4)}


def confidence_tier_report(rows: Iterable[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get("confidence_label") or "UNKNOWN")].append(row)
    report = []
    for label, items in sorted(grouped.items()):
        n = len(items)
        report.append({
            "label": label,
            "matches": n,
            "result_accuracy": round(sum(int(r["correct"]) for r in items) / n, 4),
            "mean_max_probability": round(sum(float(r["max_probability"]) for r in items) / n, 4),
            "result_brier": round(sum(float(r["brier"]) for r in items) / n, 4),
            "result_log_loss": round(sum(float(r["log_loss"]) for r in items) / n, 4),
        })
    return report
