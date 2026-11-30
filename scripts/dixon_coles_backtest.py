#!/usr/bin/env python3
"""Out-of-sample evaluation of the application's Poisson/Dixon-Coles model."""
from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import math
import re
import urllib.request
from collections import defaultdict
from typing import Any

try:
    from .backtest import coerce_match, summarize_predictions
    from .match_details import estimate_league_rho
except ImportError:  # Executed as: python scripts/dixon_coles_backtest.py
    from backtest import coerce_match, summarize_predictions
    from match_details import estimate_league_rho


UNDERSTAT_LEAGUES = {
    "EPL": ("Premier League", "EPL"),
    "La_liga": ("La Liga", "La_liga"),
    "Bundesliga": ("Bundesliga", "Bundesliga"),
    "Serie_A": ("Serie A", "Serie_A"),
    "Ligue_1": ("Ligue 1", "Ligue_1"),
}
DEFAULT_MIN_LEAGUE_MATCHES = 20
DEFAULT_MIN_TEAM_XG_MATCHES = 5
DEFAULT_RHO_PRIOR = -0.08
MAX_RHO_SAMPLE = 450
EPSILON = 1e-15


def _decode_understat_variable(html: str, variable: str) -> Any:
    pattern = rf"{re.escape(variable)}\s*=\s*JSON\.parse\('((?:\\.|[^'])*)'\)"
    match = re.search(pattern, html)
    if not match:
        raise ValueError(f"Understat variable {variable} is missing")
    raw = match.group(1).replace("\\'", "'")
    # Decode the JavaScript string layer without corrupting literal UTF-8 characters.
    quoted = '"' + raw.replace("\\", "\\\\").replace('"', '\\"') + '"'
    decoded = json.loads(quoted)
    return json.loads(decoded)


def _finite_nonnegative(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _valid_score(value: Any) -> int | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0 or not number.is_integer():
        return None
    return int(number)


def parse_understat_html(html: str, competition: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Join Understat datesData fixtures to each team's per-match xG/xGA history."""
    schedule = _decode_understat_variable(html, "datesData")
    teams_data = _decode_understat_variable(html, "teamsData")
    if not isinstance(schedule, list) or not isinstance(teams_data, dict):
        raise ValueError("Unexpected Understat payload shape")

    history_by_team_date: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    team_names: dict[str, str] = {}
    for fallback_id, team in teams_data.items():
        team_id = str(team.get("id") or fallback_id)
        team_names[team_id] = str(team.get("title") or "")
        for history in team.get("history") or []:
            day = str(history.get("date") or "")[:10]
            if day:
                history_by_team_date[(day, team_id)].append(history)

    metadata = {
        "source": "Understat",
        "competition": competition,
        "fixtures_received": len(schedule),
        "valid_results": 0,
        "complete_xg_matches": 0,
        "missing_team_history": 0,
        "invalid_results": 0,
        "duplicate_fixture_ids": 0,
    }
    matches: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for fixture in schedule:
        fixture_id = str(fixture.get("id") or "")
        if fixture_id and fixture_id in seen_ids:
            metadata["duplicate_fixture_ids"] += 1
            continue
        if fixture_id:
            seen_ids.add(fixture_id)
        if fixture.get("isResult") is False:
            continue

        day = str(fixture.get("datetime") or fixture.get("date") or "")[:10]
        home_obj, away_obj = fixture.get("h") or {}, fixture.get("a") or {}
        home_id, away_id = str(home_obj.get("id") or ""), str(away_obj.get("id") or "")
        home_name = str(home_obj.get("title") or team_names.get(home_id) or "").strip()
        away_name = str(away_obj.get("title") or team_names.get(away_id) or "").strip()
        home_rows = history_by_team_date.get((day, home_id), [])
        away_rows = history_by_team_date.get((day, away_id), [])
        home_history = home_rows[0] if len(home_rows) == 1 else None
        away_history = away_rows[0] if len(away_rows) == 1 else None
        if not home_history or not away_history or home_history.get("h_a") != "h" or away_history.get("h_a") != "a":
            metadata["missing_team_history"] += 1

        goals = fixture.get("goals") or {}
        home_goals = _valid_score(goals.get("h"))
        away_goals = _valid_score(goals.get("a"))
        if home_goals is None and home_history:
            home_goals = _valid_score(home_history.get("scored"))
        if away_goals is None and away_history:
            away_goals = _valid_score(away_history.get("scored"))
        if home_goals is None or away_goals is None:
            metadata["invalid_results"] += 1
            continue

        row = {
            "date": day,
            "home": home_name,
            "away": away_name,
            "home_goals": home_goals,
            "away_goals": away_goals,
            "competition": competition,
            "fixture_id": fixture_id or None,
            "home_xg": _finite_nonnegative(home_history.get("xG")) if home_history else None,
            "home_xga": _finite_nonnegative(home_history.get("xGA")) if home_history else None,
            "away_xg": _finite_nonnegative(away_history.get("xG")) if away_history else None,
            "away_xga": _finite_nonnegative(away_history.get("xGA")) if away_history else None,
        }
        if all(row[key] is not None for key in ("home_xg", "home_xga", "away_xg", "away_xga")):
            metadata["complete_xg_matches"] += 1
        base = coerce_match(row, competition)
        if base is None:
            metadata["invalid_results"] += 1
            continue
        base.update({key: row[key] for key in ("fixture_id", "home_xg", "home_xga", "away_xg", "away_xga")})
        matches.append(base)
        metadata["valid_results"] += 1

    return matches, metadata


def fetch_understat_season(league_code: str, season_start_year: int, timeout: int = 20) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if league_code not in UNDERSTAT_LEAGUES:
        raise ValueError(f"Unsupported Understat league: {league_code}")
    league_name, slug = UNDERSTAT_LEAGUES[league_code]
    url = f"https://understat.com/league/{slug}/{int(season_start_year)}"
    request = urllib.request.Request(url, headers={"User-Agent": "QuantPitchPWA/2.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        html = response.read().decode("utf-8", errors="replace")
    competition = f"{league_name} {season_start_year}/{str(season_start_year + 1)[-2:]}"
    matches, metadata = parse_understat_html(html, competition)
    metadata["url"] = url
    metadata["season_start_year"] = int(season_start_year)
    return matches, metadata


def _poisson_pmf(goals: int, lam: float) -> float:
    return math.exp(-lam) * (lam ** goals) / math.factorial(goals)


def dixon_coles_probabilities(lambda_home: float, lambda_away: float, rho: float) -> tuple[dict[str, float], float, int]:
    """Mirror public/app.js computeMatchModel and return 1X2 probabilities, safe rho and grid size."""
    if not all(math.isfinite(value) and value > 0 for value in (lambda_home, lambda_away)):
        raise ValueError("Poisson lambdas must be finite and positive")
    max_lambda = max(lambda_home, lambda_away)
    max_goals = min(30, max(12, math.ceil(max_lambda + 8 * math.sqrt(max_lambda))))
    safe_rho = min(max(rho, -1 / max(1, max_lambda)), 0.99, 1 / (lambda_home * lambda_away))

    mass = home_win = draw = away_win = 0.0
    cells: list[tuple[int, int, float]] = []
    for home_goals in range(max_goals + 1):
        p_home = _poisson_pmf(home_goals, lambda_home)
        for away_goals in range(max_goals + 1):
            tau = 1.0
            if home_goals == 0 and away_goals == 0:
                tau = 1 - lambda_home * lambda_away * safe_rho
            elif home_goals == 1 and away_goals == 0:
                tau = 1 + lambda_away * safe_rho
            elif home_goals == 0 and away_goals == 1:
                tau = 1 + lambda_home * safe_rho
            elif home_goals == 1 and away_goals == 1:
                tau = 1 - safe_rho
            probability = p_home * _poisson_pmf(away_goals, lambda_away) * tau
            if probability < -1e-12 or not math.isfinite(probability):
                raise ValueError("Dixon-Coles produced an invalid probability cell")
            probability = max(0.0, probability)
            cells.append((home_goals, away_goals, probability))
            mass += probability
    if not math.isfinite(mass) or mass <= 0:
        raise ValueError("Dixon-Coles probability mass is invalid")
    for home_goals, away_goals, probability in cells:
        probability /= mass
        if home_goals > away_goals:
            home_win += probability
        elif home_goals == away_goals:
            draw += probability
        else:
            away_win += probability
    total = home_win + draw + away_win
    return {"home": home_win / total, "draw": draw / total, "away": away_win / total}, safe_rho, max_goals


def run_dixon_coles_backtest(
    matches: list[dict[str, Any]],
    min_league_matches: int = DEFAULT_MIN_LEAGUE_MATCHES,
    min_team_xg_matches: int = DEFAULT_MIN_TEAM_XG_MATCHES,
) -> dict[str, Any]:
    """Reconstruct pre-match rolling xG inputs and evaluate the app's Poisson/Dixon-Coles model."""
    if min_league_matches < 1 or min_team_xg_matches < 1:
        raise ValueError("minimum history thresholds must be positive")

    normalized_candidates: list[dict[str, Any] | None] = []
    seen: dict[tuple[str, str, str, str], tuple[int, tuple[int, int]]] = {}
    conflicted: set[tuple[str, str, str, str]] = set()
    invalid_rows = duplicates_removed = conflicting_fixtures_removed = 0
    for row in matches:
        if not isinstance(row, dict):
            invalid_rows += 1
            continue
        item = coerce_match(row, row.get("competition"))
        if item is None:
            invalid_rows += 1
            continue
        for key in ("home_xg", "home_xga", "away_xg", "away_xga"):
            item[key] = _finite_nonnegative(row.get(key))
        item["fixture_id"] = row.get("fixture_id")
        fixture_key = (item["competition"], item["date"].isoformat(), item["home_key"], item["away_key"])
        score = (item["home_goals"], item["away_goals"])
        if fixture_key in conflicted:
            duplicates_removed += 1
            continue
        if fixture_key in seen:
            duplicates_removed += 1
            previous_index, previous_score = seen[fixture_key]
            if previous_score != score:
                normalized_candidates[previous_index] = None
                del seen[fixture_key]
                conflicted.add(fixture_key)
                conflicting_fixtures_removed += 1
            continue
        seen[fixture_key] = (len(normalized_candidates), score)
        normalized_candidates.append(item)
    normalized = [item for item in normalized_candidates if item is not None]
    normalized.sort(key=lambda item: (item["competition"], item["date"], item["home_key"], item["away_key"]))

    by_competition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in normalized:
        by_competition[item["competition"]].append(item)

    predictions: list[dict[str, Any]] = []
    skipped = {
        "invalid_rows": invalid_rows,
        "insufficient_league_history": 0,
        "insufficient_home_xg_history": 0,
        "insufficient_away_xg_history": 0,
    }
    for competition, comp_matches in by_competition.items():
        team_stats: dict[str, dict[str, dict[str, float]]] = defaultdict(
            lambda: {
                "home": {"played": 0, "xg": 0.0, "xga": 0.0},
                "away": {"played": 0, "xg": 0.0, "xga": 0.0},
            }
        )
        history: list[dict[str, Any]] = []
        league_count = league_home_goals = league_away_goals = 0
        index = 0
        while index < len(comp_matches):
            match_date = comp_matches[index]["date"]
            same_day = []
            while index < len(comp_matches) and comp_matches[index]["date"] == match_date:
                same_day.append(comp_matches[index])
                index += 1

            for match in same_day:
                home_stats = team_stats[match["home_key"]]["home"]
                away_stats = team_stats[match["away_key"]]["away"]
                if league_count < min_league_matches:
                    skipped["insufficient_league_history"] += 1
                    continue
                if home_stats["played"] < min_team_xg_matches:
                    skipped["insufficient_home_xg_history"] += 1
                    continue
                if away_stats["played"] < min_team_xg_matches:
                    skipped["insufficient_away_xg_history"] += 1
                    continue

                league_home = league_home_goals / league_count
                league_away = league_away_goals / league_count
                if league_home <= 0 or league_away <= 0:
                    skipped["insufficient_league_history"] += 1
                    continue
                home_xg = home_stats["xg"] / home_stats["played"]
                home_xga = home_stats["xga"] / home_stats["played"]
                away_xg = away_stats["xg"] / away_stats["played"]
                away_xga = away_stats["xga"] / away_stats["played"]
                lambda_home = min(12.0, max(0.05, home_xg * away_xga / league_home))
                lambda_away = min(12.0, max(0.05, away_xg * home_xga / league_away))
                prior_history = sorted(history, key=lambda item: item["date"], reverse=True)[:MAX_RHO_SAMPLE]
                estimated_rho = estimate_league_rho(prior_history, sample_size=MAX_RHO_SAMPLE)
                rho_input = estimated_rho if estimated_rho is not None else DEFAULT_RHO_PRIOR
                probs, safe_rho, max_goals = dixon_coles_probabilities(lambda_home, lambda_away, rho_input)
                actual = (
                    "home" if match["home_goals"] > match["away_goals"]
                    else "away" if match["home_goals"] < match["away_goals"]
                    else "draw"
                )
                predictions.append({
                    "date": match_date.isoformat(),
                    "calendar_year": str(match_date.year),
                    "competition": competition,
                    "fixture_id": match.get("fixture_id"),
                    "home": match["home"],
                    "away": match["away"],
                    "actual": actual,
                    "home_goals": match["home_goals"],
                    "away_goals": match["away_goals"],
                    "prior_league_matches": league_count,
                    "prior_home_xg_matches": home_stats["played"],
                    "prior_away_xg_matches": away_stats["played"],
                    "home_xg": round(home_xg, 6),
                    "home_xga": round(home_xga, 6),
                    "away_xg": round(away_xg, 6),
                    "away_xga": round(away_xga, 6),
                    "league_home": round(league_home, 6),
                    "league_away": round(league_away, 6),
                    "lambda_home": round(lambda_home, 6),
                    "lambda_away": round(lambda_away, 6),
                    "rho": round(safe_rho, 6),
                    "rho_source": "estimated_from_prior_results" if estimated_rho is not None else "provisional_prior_-0.08",
                    "probabilities": {key: round(value, 12) for key, value in probs.items()},
                    "probability_grid_max_goals": max_goals,
                })

            # Same-date matches update history only after all predictions for that date.
            for match in same_day:
                history.append(match)
                league_count += 1
                league_home_goals += match["home_goals"]
                league_away_goals += match["away_goals"]
                home_stats = team_stats[match["home_key"]]["home"]
                away_stats = team_stats[match["away_key"]]["away"]
                if match["home_xg"] is not None and match["home_xga"] is not None:
                    home_stats["played"] += 1
                    home_stats["xg"] += match["home_xg"]
                    home_stats["xga"] += match["home_xga"]
                if match["away_xg"] is not None and match["away_xga"] is not None:
                    away_stats["played"] += 1
                    away_stats["xg"] += match["away_xg"]
                    away_stats["xga"] += match["away_xga"]

    by_competition = {}
    by_calendar_year = {}
    by_competition_and_calendar_year = {}
    for competition in sorted({item["competition"] for item in predictions}):
        subset = [item for item in predictions if item["competition"] == competition]
        by_competition[competition] = summarize_predictions(subset)
    for year in sorted({item["calendar_year"] for item in predictions}):
        subset = [item for item in predictions if item["calendar_year"] == year]
        by_calendar_year[year] = summarize_predictions(subset)
    for competition, year in sorted({(item["competition"], item["calendar_year"]) for item in predictions}):
        subset = [item for item in predictions if item["competition"] == competition and item["calendar_year"] == year]
        by_competition_and_calendar_year[f"{competition} | {year}"] = summarize_predictions(subset)

    return {
        "schema_version": 1,
        "model": {
            "name": "poisson_dixon_coles_formula_replay",
            "replicates_public_app_js_formula": True,
            "reconstructs_inputs_as_of_forecast_date": True,
            "forecast_archive_available": False,
            "description": "Historical replay of the application's Poisson/Dixon-Coles calculation formula using rolling prior Understat xG/xGA and prior results; this is not an immutable archive of forecasts captured live.",
            "min_prior_league_matches": min_league_matches,
            "min_prior_team_xg_matches": min_team_xg_matches,
            "rho_sample_window": MAX_RHO_SAMPLE,
            "rho_fallback": DEFAULT_RHO_PRIOR,
        },
        "methodology": {
            "evaluation": "expanding-window chronological out-of-sample",
            "cutoff": "Only matches strictly earlier than the forecast date are used for every input.",
            "same_date_rule": "All fixtures on a date are forecast before any result or xG from that date is added to history.",
            "history_scope": "Each competition-season is isolated.",
            "features": "Rolling venue-specific Understat xG/xGA averages; observed prior home/away goals per match from Understat results; Dixon-Coles rho estimated only from prior results.",
            "input_parity": "The probability formula mirrors public/app.js. Historical inputs are reconstructed as-of each date; league goal baselines and rho use prior Understat results rather than the current UI's aggregate Football-Data inputs, because those current aggregates would leak future results into historical fixtures.",
            "rho": "Uses the existing estimate_league_rho calculation on up to 450 prior matches; uses the UI's documented provisional -0.08 when the estimate is unavailable.",
            "calibration": "Brier, Log Loss, reliability bins and one-vs-rest calibration intercept/slope are diagnostics only; no forecast is recalibrated on its own evaluation sample.",
        },
        "metrics": summarize_predictions(predictions),
        "by_competition": by_competition,
        "by_calendar_year": by_calendar_year,
        "by_competition_and_calendar_year": by_competition_and_calendar_year,
        "coverage": {
            "input_matches": len(matches),
            "valid_results": len(normalized),
            "duplicates_removed": duplicates_removed,
            "conflicting_fixtures_removed": conflicting_fixtures_removed,
            "matches_with_complete_xg": sum(
                1 for item in normalized
                if all(item[key] is not None for key in ("home_xg", "home_xga", "away_xg", "away_xga"))
            ),
            "predicted_matches": len(predictions),
            "skipped_matches": sum(skipped.values()),
            "skipped_reasons": skipped,
        },
        "predictions": predictions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Out-of-sample evaluation of the QuantPitch Poisson/Dixon-Coles model")
    parser.add_argument("--league", nargs="+", choices=sorted(UNDERSTAT_LEAGUES), required=True)
    parser.add_argument("--season", nargs="+", type=int, required=True, help="Understat season start year(s), e.g. 2024 2025")
    parser.add_argument("--output", default="dixon_coles_backtest_report.json")
    args = parser.parse_args()

    all_matches, ingestion = [], []
    for league_code, season in itertools.product(args.league, args.season):
        matches, metadata = fetch_understat_season(league_code, season)
        all_matches.extend(matches)
        ingestion.append(metadata)
    report = run_dixon_coles_backtest(all_matches)
    report["ingestion"] = ingestion
    from pathlib import Path
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[DIXON-COLES BACKTEST] {report['coverage']['predicted_matches']} prévisions | "
        f"Brier={report['metrics']['brier_score_multiclass']} | "
        f"LogLoss={report['metrics']['log_loss']} | rapport={output}"
    )
    return 0 if report["coverage"]["predicted_matches"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
