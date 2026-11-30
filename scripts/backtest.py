#!/usr/bin/env python3
"""Chronological out-of-sample evaluation for a transparent goals-only Poisson baseline.

This is a benchmark, not the production match model. It consumes completed match
results and never uses a fixture's result (or another result on the same date)
to predict that date's fixtures.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


MODEL_NAME = "rolling_venue_adjusted_poisson_baseline"
DEFAULT_MIN_LEAGUE_MATCHES = 20
DEFAULT_MIN_TEAM_VENUE_MATCHES = 5
DEFAULT_PRIOR_MATCHES = 5.0
DEFAULT_MAX_GOALS = 10
DEFAULT_CALIBRATION_BINS = 10
EPSILON = 1e-15


def parse_date(value: Any) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    raw = str(value or "").strip()
    if not raw:
        return None
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    try:
        return dt.date.fromisoformat(raw[:10])
    except ValueError:
        return None


def normalize_team(name: Any) -> str:
    value = unicodedata.normalize("NFKD", str(name or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _valid_goals(value: Any) -> int | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0 or not number.is_integer():
        return None
    return int(number)


def coerce_match(row: dict[str, Any], competition: str | None = None) -> dict[str, Any] | None:
    """Normalize a row from Football-Data or the project's compact history schema."""
    match_date = parse_date(row.get("date", row.get("d", row.get("Date"))))
    home = str(row.get("home", row.get("h", row.get("HomeTeam", row.get("Home", "")))) or "").strip()
    away = str(row.get("away", row.get("a", row.get("AwayTeam", row.get("Away", "")))) or "").strip()
    hg = _valid_goals(row.get("home_goals", row.get("ih", row.get("FTHG", row.get("HG")))))
    ag = _valid_goals(row.get("away_goals", row.get("ia", row.get("FTAG", row.get("AG")))))
    comp = str(competition or row.get("competition") or row.get("league") or "unknown").strip()
    if match_date is None or not home or not away or not normalize_team(home) or not normalize_team(away):
        return None
    if normalize_team(home) == normalize_team(away) or hg is None or ag is None:
        return None
    return {
        "date": match_date,
        "home": home,
        "away": away,
        "home_key": normalize_team(home),
        "away_key": normalize_team(away),
        "home_goals": hg,
        "away_goals": ag,
        "competition": comp,
        "calendar_year": str(match_date.year),
    }


def load_csv(path: str | Path, competition: str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load and validate a Football-Data-style CSV without making network requests."""
    source = Path(path)
    comp = competition or source.stem
    metadata = {
        "path": str(source),
        "competition": comp,
        "rows_received": 0,
        "valid_matches": 0,
        "invalid_rows": 0,
        "duplicate_rows": 0,
        "conflicting_duplicates": 0,
    }
    matches: list[dict[str, Any] | None] = []
    seen: dict[tuple[str, str, str], tuple[int, int, int]] = {}
    conflicted: set[tuple[str, str, str]] = set()
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        metadata["columns"] = reader.fieldnames or []
        for row in reader:
            metadata["rows_received"] += 1
            match = coerce_match(row, comp)
            if match is None:
                metadata["invalid_rows"] += 1
                continue
            key = (match["date"].isoformat(), match["home_key"], match["away_key"])
            score = (match["home_goals"], match["away_goals"])
            if key in conflicted:
                metadata["duplicate_rows"] += 1
                continue
            if key in seen:
                metadata["duplicate_rows"] += 1
                previous_index, previous_hg, previous_ag = seen[key]
                if (previous_hg, previous_ag) != score:
                    metadata["conflicting_duplicates"] += 1
                    matches[previous_index] = None
                    conflicted.add(key)
                    del seen[key]
                continue
            seen[key] = (len(matches), score[0], score[1])
            matches.append(match)
    matches = [match for match in matches if match is not None]
    metadata["valid_matches"] = len(matches)
    metadata["conflicted_fixture_keys_removed"] = len(conflicted)
    return matches, metadata


def _poisson_distribution(lam: float, max_goals: int) -> list[float]:
    if not math.isfinite(lam) or lam <= 0:
        raise ValueError("lambda must be finite and positive")
    values = [math.exp(-lam)]
    for goals in range(1, max_goals + 1):
        values.append(values[-1] * lam / goals)
    total = sum(values)
    if total <= 0 or not math.isfinite(total):
        raise ValueError("invalid Poisson probability mass")
    return [value / total for value in values]


def outcome_probabilities(lambda_home: float, lambda_away: float, max_goals: int = DEFAULT_MAX_GOALS) -> dict[str, float]:
    """Return normalized 1X2 probabilities from two truncated, renormalized Poisson PMFs."""
    if max_goals < 1:
        raise ValueError("max_goals must be at least 1")
    home_dist = _poisson_distribution(lambda_home, max_goals)
    away_dist = _poisson_distribution(lambda_away, max_goals)
    home_win = draw = away_win = 0.0
    for home_goals, p_home in enumerate(home_dist):
        for away_goals, p_away in enumerate(away_dist):
            mass = p_home * p_away
            if home_goals > away_goals:
                home_win += mass
            elif home_goals == away_goals:
                draw += mass
            else:
                away_win += mass
    total = home_win + draw + away_win
    return {
        "home": home_win / total,
        "draw": draw / total,
        "away": away_win / total,
    }


def _shrunk_ratio(total: int, played: int, league_mean: float, prior_matches: float) -> float:
    if league_mean <= 0 or played < 0 or prior_matches < 0:
        raise ValueError("invalid rate inputs")
    if played + prior_matches <= 0:
        return 1.0
    shrunk_rate = (total + prior_matches * league_mean) / (played + prior_matches)
    return shrunk_rate / league_mean


def _new_team_stats() -> dict[str, dict[str, int]]:
    return {
        "home": {"played": 0, "gf": 0, "ga": 0},
        "away": {"played": 0, "gf": 0, "ga": 0},
    }


def _calibration_fit(probabilities: list[float], outcomes: list[int]) -> dict[str, Any]:
    """Fit one-vs-rest logistic recalibration diagnostics; does not alter forecasts."""
    if len(probabilities) < 20 or len(set(outcomes)) < 2:
        return {"intercept": None, "slope": None, "status": "insufficient_sample_or_single_class"}
    xs = [math.log(max(EPSILON, min(1 - EPSILON, p)) / (1 - max(EPSILON, min(1 - EPSILON, p)))) for p in probabilities]
    intercept, slope = 0.0, 1.0
    for _ in range(60):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in zip(xs, outcomes):
            z = max(-35.0, min(35.0, intercept + slope * x))
            fitted = 1.0 / (1.0 + math.exp(-z))
            weight = max(1e-12, fitted * (1.0 - fitted))
            residual = y - fitted
            g0 += residual
            g1 += residual * x
            h00 += weight
            h01 += weight * x
            h11 += weight * x * x
        h00 += 1e-8
        h11 += 1e-8
        determinant = h00 * h11 - h01 * h01
        if determinant <= 1e-12 or not math.isfinite(determinant):
            return {"intercept": None, "slope": None, "status": "singular_fit"}
        step0 = (g0 * h11 - g1 * h01) / determinant
        step1 = (g1 * h00 - g0 * h01) / determinant
        step0 = max(-2.0, min(2.0, step0))
        step1 = max(-2.0, min(2.0, step1))
        intercept = max(-20.0, min(20.0, intercept + step0))
        slope = max(-20.0, min(20.0, slope + step1))
        if max(abs(step0), abs(step1)) < 1e-7:
            break
    return {
        "intercept": round(intercept, 6),
        "slope": round(slope, 6),
        "status": "estimated",
    }


def _class_calibration(predictions: list[dict[str, Any]], outcome_key: str, bins: int) -> dict[str, Any]:
    probs = [item["probabilities"][outcome_key] for item in predictions]
    outcomes = [int(item["actual"] == outcome_key) for item in predictions]
    reliability = []
    for index in range(bins):
        low, high = index / bins, (index + 1) / bins
        selected = [
            (probability, outcome)
            for probability, outcome in zip(probs, outcomes)
            if low <= probability < high or (index == bins - 1 and probability == 1.0)
        ]
        reliability.append({
            "bin_lower": round(low, 4),
            "bin_upper": round(high, 4),
            "count": len(selected),
            "mean_predicted": round(sum(p for p, _ in selected) / len(selected), 6) if selected else None,
            "observed_rate": round(sum(y for _, y in selected) / len(selected), 6) if selected else None,
        })
    return {
        "calibration": _calibration_fit(probs, outcomes),
        "reliability_bins": reliability,
    }


def summarize_predictions(predictions: list[dict[str, Any]], bins: int = DEFAULT_CALIBRATION_BINS) -> dict[str, Any]:
    if not predictions:
        return {
            "sample_size": 0,
            "accuracy": None,
            "brier_score_multiclass": None,
            "log_loss": None,
            "calibration": {},
        }
    brier_values, log_losses, correct = [], [], 0
    for item in predictions:
        probs = item["probabilities"]
        brier_values.append(sum((probs[key] - int(item["actual"] == key)) ** 2 for key in ("home", "draw", "away")))
        log_losses.append(-math.log(max(EPSILON, probs[item["actual"]])))
        correct += int(max(probs, key=probs.get) == item["actual"])
    return {
        "sample_size": len(predictions),
        "accuracy": round(correct / len(predictions), 6),
        "brier_score_multiclass": round(sum(brier_values) / len(brier_values), 6),
        "brier_definition": "mean per-match sum of squared errors across home/draw/away classes; lower is better",
        "log_loss": round(sum(log_losses) / len(log_losses), 6),
        "log_loss_definition": "mean negative natural log probability assigned to the observed outcome; lower is better",
        "calibration": {
            key: _class_calibration(predictions, key, bins)
            for key in ("home", "draw", "away")
        },
    }


def run_backtest(
    matches: list[dict[str, Any]],
    min_league_matches: int = DEFAULT_MIN_LEAGUE_MATCHES,
    min_team_venue_matches: int = DEFAULT_MIN_TEAM_VENUE_MATCHES,
    prior_matches: float = DEFAULT_PRIOR_MATCHES,
    max_goals: int = DEFAULT_MAX_GOALS,
    calibration_bins: int = DEFAULT_CALIBRATION_BINS,
) -> dict[str, Any]:
    """Expanding-window evaluation; same-date fixtures are forecast before any are added."""
    if min_league_matches < 1 or min_team_venue_matches < 1 or prior_matches < 0:
        raise ValueError("minimum history must be positive and prior_matches non-negative")
    normalized: list[dict[str, Any] | None] = []
    seen: dict[tuple[str, str, str, str], tuple[int, int]] = {}
    conflicted: set[tuple[str, str, str, str]] = set()
    duplicates_removed = conflicting_fixtures_removed = 0
    invalid_rows = 0
    for row in matches:
        if not isinstance(row, dict):
            invalid_rows += 1
            continue
        item = coerce_match(row, row.get("competition"))
        if item is None:
            invalid_rows += 1
            continue
        key = (item["competition"], item["date"].isoformat(), item["home_key"], item["away_key"])
        score = (item["home_goals"], item["away_goals"])
        if key in conflicted:
            duplicates_removed += 1
            continue
        if key in seen:
            duplicates_removed += 1
            previous_index, previous_score = seen[key]
            if previous_score != score:
                normalized[previous_index] = None
                del seen[key]
                conflicted.add(key)
                conflicting_fixtures_removed += 1
            continue
        seen[key] = (len(normalized), score)
        normalized.append(item)
    normalized = [item for item in normalized if item is not None]
    normalized.sort(key=lambda item: (item["competition"], item["date"], item["home_key"], item["away_key"]))

    by_competition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in normalized:
        by_competition[item["competition"]].append(item)

    predictions: list[dict[str, Any]] = []
    skipped = {"insufficient_league_history": 0, "insufficient_team_venue_history": 0, "invalid_rows": invalid_rows}

    for competition, comp_matches in by_competition.items():
        team_stats: dict[str, dict[str, dict[str, int]]] = defaultdict(_new_team_stats)
        league_count = league_home_goals = league_away_goals = 0
        index = 0
        while index < len(comp_matches):
            match_date = comp_matches[index]["date"]
            same_day = []
            while index < len(comp_matches) and comp_matches[index]["date"] == match_date:
                same_day.append(comp_matches[index])
                index += 1

            # All forecasts for a date use only completed matches strictly before that date.
            for match in same_day:
                home_stats = team_stats[match["home_key"]]["home"]
                away_stats = team_stats[match["away_key"]]["away"]
                if league_count < min_league_matches:
                    skipped["insufficient_league_history"] += 1
                    continue
                if home_stats["played"] < min_team_venue_matches or away_stats["played"] < min_team_venue_matches:
                    skipped["insufficient_team_venue_history"] += 1
                    continue
                league_home_avg = league_home_goals / league_count
                league_away_avg = league_away_goals / league_count
                if league_home_avg <= 0 or league_away_avg <= 0:
                    skipped["insufficient_league_history"] += 1
                    continue

                home_attack = _shrunk_ratio(home_stats["gf"], home_stats["played"], league_home_avg, prior_matches)
                away_defence = _shrunk_ratio(away_stats["ga"], away_stats["played"], league_home_avg, prior_matches)
                away_attack = _shrunk_ratio(away_stats["gf"], away_stats["played"], league_away_avg, prior_matches)
                home_defence = _shrunk_ratio(home_stats["ga"], home_stats["played"], league_away_avg, prior_matches)
                lambda_home = max(0.05, min(5.0, league_home_avg * home_attack * away_defence))
                lambda_away = max(0.05, min(5.0, league_away_avg * away_attack * home_defence))
                probs = outcome_probabilities(lambda_home, lambda_away, max_goals)
                actual = (
                    "home" if match["home_goals"] > match["away_goals"]
                    else "away" if match["home_goals"] < match["away_goals"]
                    else "draw"
                )
                predictions.append({
                    "date": match_date.isoformat(),
                    "calendar_year": match["calendar_year"],
                    "competition": competition,
                    "home": match["home"],
                    "away": match["away"],
                    "actual": actual,
                    "home_goals": match["home_goals"],
                    "away_goals": match["away_goals"],
                    "prior_league_matches": league_count,
                    "prior_home_venue_matches": home_stats["played"],
                    "prior_away_venue_matches": away_stats["played"],
                    "lambda_home": round(lambda_home, 6),
                    "lambda_away": round(lambda_away, 6),
                    "probabilities": {key: round(value, 12) for key, value in probs.items()},
                })

            # Update only after every fixture on this date has been forecast.
            for match in same_day:
                home_stats = team_stats[match["home_key"]]["home"]
                away_stats = team_stats[match["away_key"]]["away"]
                home_stats["played"] += 1
                home_stats["gf"] += match["home_goals"]
                home_stats["ga"] += match["away_goals"]
                away_stats["played"] += 1
                away_stats["gf"] += match["away_goals"]
                away_stats["ga"] += match["home_goals"]
                league_count += 1
                league_home_goals += match["home_goals"]
                league_away_goals += match["away_goals"]

    by_comp = {}
    by_year = {}
    by_comp_year = {}
    for competition in sorted({item["competition"] for item in predictions}):
        subset = [item for item in predictions if item["competition"] == competition]
        by_comp[competition] = summarize_predictions(subset, calibration_bins)
    for year in sorted({item["calendar_year"] for item in predictions}):
        subset = [item for item in predictions if item["calendar_year"] == year]
        by_year[year] = summarize_predictions(subset, calibration_bins)
    for competition, year in sorted({(item["competition"], item["calendar_year"]) for item in predictions}):
        subset = [
            item for item in predictions
            if item["competition"] == competition and item["calendar_year"] == year
        ]
        by_comp_year[f"{competition} | {year}"] = summarize_predictions(subset, calibration_bins)

    summary = summarize_predictions(predictions, calibration_bins)
    return {
        "schema_version": 1,
        "model": {
            "name": MODEL_NAME,
            "production_model": False,
            "description": "Transparent rolling venue-adjusted Poisson benchmark using historical goals only; not the application's production forecast.",
            "min_prior_league_matches": min_league_matches,
            "min_prior_team_venue_matches": min_team_venue_matches,
            "shrinkage_prior_matches": prior_matches,
            "maximum_goals_per_team_in_probability_grid": max_goals,
        },
        "methodology": {
            "evaluation": "expanding-window chronological out-of-sample",
            "cutoff": "Only matches with dates strictly earlier than the forecast date are used.",
            "same_date_rule": "All fixtures on a date are forecast before any result from that date is added to history.",
            "history_scope": "Each competition has an isolated history; no cross-competition pooling.",
            "features": "Completed match goals only; no future standings, post-match xG, closing data or current-season aggregates.",
            "season_grouping": "Calendar year, explicitly not a league-season identifier.",
            "calibration": "One-vs-rest diagnostic fit on held-out predictions; diagnostics do not modify forecasts.",
        },
        "metrics": summary,
        "by_competition": by_comp,
        "by_calendar_year": by_year,
        "by_competition_and_calendar_year": by_comp_year,
        "coverage": {
            "input_matches": len(matches),
            "valid_matches": len(normalized),
            "duplicates_removed": duplicates_removed,
            "conflicting_fixtures_removed": conflicting_fixtures_removed,
            "predicted_matches": len(predictions),
            "skipped_matches": sum(skipped.values()),
            "skipped_reasons": skipped,
        },
        "predictions": predictions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Chronological out-of-sample Poisson benchmark evaluation")
    parser.add_argument("--input", nargs="+", required=True, help="One or more Football-Data CSV files")
    parser.add_argument("--competition", help="Competition name when one input file is supplied; otherwise filenames are used")
    parser.add_argument("--output", default="backtest_report.json", help="JSON report output path")
    parser.add_argument("--min-league-matches", type=int, default=DEFAULT_MIN_LEAGUE_MATCHES)
    parser.add_argument("--min-team-venue-matches", type=int, default=DEFAULT_MIN_TEAM_VENUE_MATCHES)
    parser.add_argument("--prior-matches", type=float, default=DEFAULT_PRIOR_MATCHES)
    args = parser.parse_args()

    if args.competition and len(args.input) != 1:
        parser.error("--competition can only be used with one --input file")
    all_matches, ingestion = [], []
    for input_path in args.input:
        competition = args.competition if args.competition else Path(input_path).stem
        rows, metadata = load_csv(input_path, competition)
        all_matches.extend(rows)
        ingestion.append(metadata)
    report = run_backtest(
        all_matches,
        min_league_matches=args.min_league_matches,
        min_team_venue_matches=args.min_team_venue_matches,
        prior_matches=args.prior_matches,
    )
    report["ingestion"] = ingestion
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[BACKTEST] {report['coverage']['predicted_matches']} prévisions | "
        f"Brier={report['metrics']['brier_score_multiclass']} | "
        f"LogLoss={report['metrics']['log_loss']} | rapport={output}"
    )
    return 0 if report["coverage"]["predicted_matches"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
