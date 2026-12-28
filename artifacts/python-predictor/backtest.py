"""Replay the live football model on one season and validate on the next."""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from statistics import mean
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.stats import poisson

from app import LEAGUES, OracleX, predictor
from calibration import multiclass_brier, multiclass_log_loss

GOALS = np.arange(16)
OUTCOME = np.where(GOALS[:, None] > GOALS, 0, np.where(GOALS[:, None] == GOALS, 1, 2))


@dataclass(frozen=True)
class Forecast:
    league: str
    day: str
    home_goals: int
    away_goals: int
    home_xg: float
    away_xg: float
    probabilities: np.ndarray
    league_prior: np.ndarray

    @property
    def actual(self) -> int:
        return 0 if self.home_goals > self.away_goals else 1 if self.home_goals == self.away_goals else 2


def replay(
    engine: OracleX, league: str, season: pd.DataFrame, history: pd.DataFrame, limit: int | None,
) -> tuple[list[Forecast], list[dict]]:
    rows = []
    skipped = []
    for day, fixtures in (season.tail(limit) if limit else season).groupby("Date", sort=True):
        past = history[history.Date < day]
        season_past = season[season.Date < day]
        if len(past) < 60:
            raise ValueError(f"Too little pre-match history for {league} on {day.date()}")
        margin = past.FTHG - past.FTAG
        prior = np.array([(margin > 0).mean(), (margin == 0).mean(), (margin < 0).mean()])
        # Football-Data uses match dates. Exclude the whole day, including
        # earlier kickoffs, and evaluate form using the date of the forecast.
        with patch.object(engine, "fetch", return_value=(season_past, past)), patch("app.datetime") as clock:
            clock.now.return_value = day.to_pydatetime()
            for match in fixtures.itertuples():
                result, error = engine.analyze(league, match.HomeTeam, match.AwayTeam)
                if result is None:
                    if error and error.startswith("No completed match history"):
                        skipped.append({"league": league, "date": day.date().isoformat(),
                                        "home": match.HomeTeam, "away": match.AwayTeam, "reason": error})
                        continue
                    raise ValueError(f"{league} {day.date()} {match.HomeTeam} vs {match.AwayTeam}: {error}")
                probs = np.array([result[key] for key in ("hw", "dr", "aw")])
                rows.append(Forecast(
                    league, day.date().isoformat(), int(match.FTHG), int(match.FTAG),
                    result["hXg"], result["aXg"], probs / probs.sum(), prior,
                ))
    return rows, skipped


def outcome_forecast(row: Forecast, power: float, draw_weight: float, prior_weight: float) -> np.ndarray:
    probs = row.probabilities ** power
    probs[1] *= draw_weight
    return (1 - prior_weight) * probs / probs.sum() + prior_weight * row.league_prior


def score_matrix(row: Forecast, home_scale: float, away_scale: float) -> np.ndarray:
    goals = np.outer(poisson.pmf(GOALS, row.home_xg * home_scale), poisson.pmf(GOALS, row.away_xg * away_scale))
    return goals / goals.sum()


def align_scores(scores: np.ndarray, probabilities: np.ndarray) -> np.ndarray:
    mass = np.bincount(OUTCOME.ravel(), weights=scores.ravel(), minlength=3)
    return scores * (probabilities / mass)[OUTCOME]


def evaluate(rows: list[Forecast], outcome_fit=(1.0, 1.0, 0.0), goal_fit=(1.0, 1.0), align=False, baseline=False) -> dict:
    correct = []
    brier = []
    log_loss = []
    score_loss = []
    first = []
    top_three = []
    for row in rows:
        probs = row.league_prior if baseline else outcome_forecast(row, *outcome_fit)
        correct.append(int(probs.argmax() == row.actual))
        brier.append(multiclass_brier(probs, row.actual))
        log_loss.append(multiclass_log_loss(probs, row.actual))
        if baseline:
            continue
        scores = score_matrix(row, *goal_fit)
        if align:
            scores = align_scores(scores, probs)
        index = row.home_goals * len(GOALS) + row.away_goals
        inside_grid = max(row.home_goals, row.away_goals) < len(GOALS)
        flat = scores.ravel()
        ranked = np.argsort(-flat, kind="stable")[:3]
        score_loss.append(-np.log(max(flat[index] if inside_grid else 0, 1e-12)))
        first.append(int(inside_grid and index == ranked[0]))
        top_three.append(int(inside_grid and index in ranked))

    # Count disjoint seven-fixture blocks within each league. These are
    # consecutive fixtures, since the input feed has no matchweek field.
    blocks = []
    for league in sorted({row.league for row in rows}):
        hits = [hit for row, hit in zip(rows, correct) if row.league == league]
        blocks.extend(sum(hits[i:i + 7]) for i in range(0, len(hits) - 6, 7))
    result = {
        "matches": len(rows), "correct_outcomes": sum(correct),
        "outcome_accuracy": mean(correct), "outcome_brier": mean(brier),
        "outcome_log_loss": mean(log_loss), "seven_match_blocks": len(blocks),
        "blocks_at_least": {hits: sum(count >= hits for count in blocks) for hits in range(4, 8)},
    }
    if not baseline:
        result.update(exact_hits=sum(first), top_three_hits=sum(top_three), score_log_loss=float(mean(score_loss)))
    return result


def fit(rows: list[Forecast]) -> tuple[tuple[float, ...], tuple[float, float]]:
    settings = product((1.0, 0.75, 1.25, 1.5, 2.0), (1.0, 0.85, 1.15), (0.0, 0.15, 0.3))
    outcome_fit = min(settings, key=lambda params: mean(
        multiclass_log_loss(outcome_forecast(row, *params), row.actual) for row in rows
    ))
    # Pseudo-goals shrink the estimate toward the original goal rates.
    home = (20 + sum(row.home_goals for row in rows)) / (20 + sum(row.home_xg for row in rows))
    away = (20 + sum(row.away_goals for row in rows)) / (20 + sum(row.away_xg for row in rows))
    total = (40 + sum(row.home_goals + row.away_goals for row in rows)) / (
        40 + sum(row.home_xg + row.away_xg for row in rows)
    )
    goal_fit = min(((1.0, 1.0), (home, away), (total, total)), key=lambda params: evaluate(
        rows, outcome_fit, params, align=True
    )["score_log_loss"])
    return outcome_fit, goal_fit


def compare_shot_history(
    season_data: dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]],
    train_limit: int,
    test_limit: int | None,
) -> dict:
    weights = (0.0, 0.35, 0.65)
    engines = {weight: OracleX(shot_history_weight=weight) for weight in weights}
    training = {weight: [] for weight in weights}
    skipped = {"training": [], "testing": []}
    for league, (previous, _, history) in season_data.items():
        print(f"Fitting shot history on {league}", flush=True)
        for weight, engine in engines.items():
            rows, exclusions = replay(engine, league, previous, history, train_limit)
            training[weight].extend(rows)
            if weight == 0.0:
                skipped["training"].extend(exclusions)

    training_metrics = {weight: evaluate(rows) for weight, rows in training.items()}
    trial = min(weights[1:], key=lambda weight: training_metrics[weight]["outcome_log_loss"])
    validated = {}
    for label, weight in (("original", 0.0), ("trial", trial)):
        combined = []
        per_league = {}
        for league, (_, current, history) in season_data.items():
            rows, exclusions = replay(engines[weight], league, current, history, test_limit)
            per_league[league] = evaluate(rows)
            combined.extend(rows)
            if weight == 0.0:
                skipped["testing"].extend(exclusions)
        validated[label] = {"combined": evaluate(combined), "leagues": per_league}

    return {"shot_history_weight": trial, "training": training_metrics, "held_out": validated, "skipped": skipped}


def print_report(report: dict, path: Path | None) -> None:
    output = json.dumps(report, indent=2)
    print(output)
    if path is not None:
        path.write_text(output + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--leagues", nargs="+", default=["england", "spain"],
                        choices=[key for key, league in LEAGUES.items() if league["csv"]])
    parser.add_argument("--train-limit", type=int, default=100, help="Latest previous-season fixtures per league")
    parser.add_argument("--test-limit", type=int, help="Latest current-season fixtures per league (default all)")
    parser.add_argument("--shot-history", action="store_true", help="Test additional shot-on-target data")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.train_limit < 1 or (args.test_limit is not None and args.test_limit < 1):
        parser.error("fixture limits must be positive")

    engine = predictor
    season_data = {}
    for league in dict.fromkeys(args.leagues):
        csv = LEAGUES[league]["csv"]
        previous = engine._fetch_raw("prev", csv)
        current, combined = engine.fetch(league)
        if previous is None or current is None or combined is None:
            parser.error(f"Missing season data for {league}")
        season_data[league] = previous, current, combined
    if max(previous.Date.max() for previous, _, _ in season_data.values()) >= min(
        current.Date.min() for _, current, _ in season_data.values()
    ):
        parser.error("Training and testing dates overlap across leagues")
    if args.shot_history:
        print_report(compare_shot_history(season_data, args.train_limit, args.test_limit), args.output)
        return

    train, test = [], []
    skipped_train, skipped_test = [], []
    for league, (previous, current, combined) in season_data.items():
        print(f"Replaying {league}", flush=True)
        training_rows, training_skipped = replay(engine, league, previous, combined, args.train_limit)
        test_rows, test_skipped = replay(engine, league, current, combined, args.test_limit)
        if not training_rows or not test_rows:
            parser.error(f"No usable training or testing forecasts for {league}")
        train.extend(training_rows)
        test.extend(test_rows)
        skipped_train.extend(training_skipped)
        skipped_test.extend(test_skipped)

    outcome_fit, goal_fit = fit(train)
    report = {
        "training": {"matches": len(train), "first": min(row.day for row in train), "last": max(row.day for row in train)},
        "testing": {"matches": len(test), "first": min(row.day for row in test), "last": max(row.day for row in test)},
        "skipped": {"training": skipped_train, "testing": skipped_test},
        "candidate": {"outcome_power": outcome_fit[0], "draw_weight": outcome_fit[1], "league_prior_weight": outcome_fit[2],
                      "home_goal_scale": goal_fit[0], "away_goal_scale": goal_fit[1]},
        "held_out": {},
    }
    for label in ("combined", *dict.fromkeys(args.leagues)):
        rows = test if label == "combined" else [row for row in test if row.league == label]
        report["held_out"][label] = {
            "live": evaluate(rows),
            "league_baseline": evaluate(rows, baseline=True),
            "candidate": evaluate(rows, outcome_fit, goal_fit, align=True),
        }
    print_report(report, args.output)


if __name__ == "__main__":
    main()
