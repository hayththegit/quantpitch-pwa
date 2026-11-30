import csv
import datetime as dt
import tempfile
import unittest
from pathlib import Path

from scripts import backtest


class BacktestInputTests(unittest.TestCase):
    def test_parse_supported_dates_and_reject_invalid(self):
        self.assertEqual(backtest.parse_date("30/11/2026"), dt.date(2026, 11, 30))
        self.assertEqual(backtest.parse_date("2026-11-30"), dt.date(2026, 11, 30))
        self.assertIsNone(backtest.parse_date("not-a-date"))

    def test_coerce_rejects_missing_fractional_negative_and_self_matches(self):
        base = {"date": "2026-01-01", "home": "Alpha", "away": "Beta", "home_goals": 1, "away_goals": 0}
        self.assertIsNotNone(backtest.coerce_match(base, "Test"))
        for change in (
            {"date": "bad"},
            {"home": ""},
            {"home_goals": None},
            {"home_goals": 1.5},
            {"away_goals": -1},
            {"away": "Alpha"},
        ):
            row = {**base, **change}
            self.assertIsNone(backtest.coerce_match(row, "Test"))

    def test_csv_loader_counts_invalid_and_duplicate_rows(self):
        content = (
            "Date,HomeTeam,AwayTeam,FTHG,FTAG\n"
            "01/01/2026,Alpha,Beta,1,0\n"
            "01/01/2026,Alpha,Beta,1,0\n"
            "01/01/2026,Gamma,Delta,2,0\n"
            "01/01/2026,Gamma,Delta,0,2\n"
            "bad-date,Epsilon,Zeta,0,0\n"
            "02/01/2026,Epsilon,Zeta,1.5,0\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "league.csv"
            path.write_text(content, encoding="utf-8")
            matches, meta = backtest.load_csv(path)
        self.assertEqual(len(matches), 1)
        self.assertEqual(meta["rows_received"], 6)
        self.assertEqual(meta["valid_matches"], 1)
        self.assertEqual(meta["duplicate_rows"], 2)
        self.assertEqual(meta["conflicting_duplicates"], 1)
        self.assertEqual(meta["conflicted_fixture_keys_removed"], 1)
        self.assertEqual(meta["invalid_rows"], 2)


class BacktestModelTests(unittest.TestCase):
    def make_history(self):
        rows = []
        # Each team receives five prior home and away matches before the test date.
        for day in range(1, 6):
            date = f"2025-01-{day:02d}"
            rows.extend([
                {"date": date, "home": "Alpha", "away": f"Guest{day}", "home_goals": 2, "away_goals": 0, "competition": "League A"},
                {"date": date, "home": f"Visitor{day}", "away": "Beta", "home_goals": 0, "away_goals": 1, "competition": "League A"},
            ])
        return rows

    def test_probability_distribution_is_normalized_and_finite(self):
        probs = backtest.outcome_probabilities(1.7, 1.1)
        self.assertAlmostEqual(sum(probs.values()), 1.0, places=12)
        self.assertTrue(all(0 <= value <= 1 for value in probs.values()))

    def test_same_day_results_never_leak_into_same_day_forecasts(self):
        rows = self.make_history()
        rows.extend([
            {"date": "2025-01-06", "home": "Alpha", "away": "Beta", "home_goals": 8, "away_goals": 0, "competition": "League A"},
            {"date": "2025-01-06", "home": "Aardvark", "away": "Baker", "home_goals": 0, "away_goals": 7, "competition": "League A"},
            {"date": "2025-01-07", "home": "Alpha", "away": "Beta", "home_goals": 1, "away_goals": 1, "competition": "League A"},
        ])
        report = backtest.run_backtest(rows, min_league_matches=10, min_team_venue_matches=5)
        jan6 = [p for p in report["predictions"] if p["date"] == "2025-01-06"]
        jan7 = [p for p in report["predictions"] if p["date"] == "2025-01-07"]
        self.assertEqual(len(jan6), 1)
        self.assertTrue(all(p["prior_league_matches"] == 10 for p in jan6))
        self.assertEqual(len(jan7), 1)
        self.assertEqual(jan7[0]["prior_league_matches"], 12)

    def test_conflicting_duplicate_fixtures_are_both_excluded(self):
        rows = self.make_history()
        rows.extend([
            {"date": "2025-01-06", "home": "Alpha", "away": "Beta", "home_goals": 8, "away_goals": 0, "competition": "League A"},
            {"date": "2025-01-06", "home": "Alpha", "away": "Beta", "home_goals": 0, "away_goals": 7, "competition": "League A"},
            {"date": "2025-01-07", "home": "Alpha", "away": "Beta", "home_goals": 1, "away_goals": 1, "competition": "League A"},
        ])
        report = backtest.run_backtest(rows, min_league_matches=10, min_team_venue_matches=5)
        self.assertFalse(any(p["date"] == "2025-01-06" for p in report["predictions"]))
        jan7 = next(p for p in report["predictions"] if p["date"] == "2025-01-07")
        self.assertEqual(jan7["prior_league_matches"], 10)
        self.assertEqual(report["coverage"]["conflicting_fixtures_removed"], 1)

    def test_competitions_have_isolated_history(self):
        rows = self.make_history()
        rows.append({"date": "2025-01-06", "home": "Alpha", "away": "Beta", "home_goals": 1, "away_goals": 0, "competition": "League B"})
        report = backtest.run_backtest(rows, min_league_matches=5, min_team_venue_matches=5)
        self.assertFalse(any(p["competition"] == "League B" for p in report["predictions"]))
        self.assertGreaterEqual(report["coverage"]["skipped_reasons"]["insufficient_league_history"], 1)

    def test_team_venue_history_is_required(self):
        rows = self.make_history()
        rows.append({"date": "2025-01-06", "home": "NewTeam", "away": "Beta", "home_goals": 0, "away_goals": 0, "competition": "League A"})
        report = backtest.run_backtest(rows, min_league_matches=5, min_team_venue_matches=5)
        self.assertFalse(any(p["date"] == "2025-01-06" for p in report["predictions"]))
        self.assertGreater(report["coverage"]["skipped_reasons"]["insufficient_team_venue_history"], 0)

    def test_forecasts_are_order_invariant(self):
        rows = self.make_history()
        rows.append({"date": "2025-01-06", "home": "Alpha", "away": "Beta", "home_goals": 1, "away_goals": 1, "competition": "League A"})
        a = backtest.run_backtest(rows, min_league_matches=5, min_team_venue_matches=5)
        b = backtest.run_backtest(list(reversed(rows)), min_league_matches=5, min_team_venue_matches=5)
        self.assertEqual(a["predictions"], b["predictions"])

    def test_report_metrics_and_calendar_year_groups_are_present(self):
        rows = self.make_history()
        rows.append({"date": "2025-01-06", "home": "Alpha", "away": "Beta", "home_goals": 1, "away_goals": 1, "competition": "League A"})
        report = backtest.run_backtest(rows, min_league_matches=5, min_team_venue_matches=5)
        self.assertEqual(report["metrics"]["sample_size"], 1)
        self.assertIsNotNone(report["metrics"]["brier_score_multiclass"])
        self.assertIsNotNone(report["metrics"]["log_loss"])
        self.assertIn("2025", report["by_calendar_year"])
        self.assertIn("League A | 2025", report["by_competition_and_calendar_year"])
        self.assertFalse(report["model"]["production_model"])
        self.assertEqual(report["methodology"]["season_grouping"], "Calendar year, explicitly not a league-season identifier.")

    def test_calibration_diagnostics_report_insufficient_sample(self):
        report = backtest.summarize_predictions([
            {"actual": "home", "probabilities": {"home": 0.6, "draw": 0.2, "away": 0.2}}
        ])
        self.assertEqual(report["sample_size"], 1)
        self.assertEqual(report["calibration"]["home"]["calibration"]["status"], "insufficient_sample_or_single_class")
        self.assertEqual(len(report["calibration"]["draw"]["reliability_bins"]), 10)

    def test_calibration_fit_is_diagnostic_and_returns_parameters_when_supported(self):
        probabilities = [0.1 + (i % 8) * 0.1 for i in range(80)]
        outcomes = [int((i % 8) >= 4) for i in range(80)]
        result = backtest._calibration_fit(probabilities, outcomes)
        self.assertEqual(result["status"], "estimated")
        self.assertIsNotNone(result["intercept"])
        self.assertIsNotNone(result["slope"])

    def test_missing_history_produces_no_fake_predictions(self):
        report = backtest.run_backtest([
            {"date": "2025-01-01", "home": "Alpha", "away": "Beta", "home_goals": 0, "away_goals": 0, "competition": "League A"}
        ])
        self.assertEqual(report["coverage"]["predicted_matches"], 0)
        self.assertIsNone(report["metrics"]["brier_score_multiclass"])
        self.assertEqual(report["coverage"]["skipped_reasons"]["insufficient_league_history"], 1)


if __name__ == "__main__":
    unittest.main()
