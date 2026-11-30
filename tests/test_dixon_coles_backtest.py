import json
import unittest

from scripts import dixon_coles_backtest as dc


def js_json(value):
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    raw = raw.replace("\\", "\\\\").replace("'", "\\'")
    return "JSON.parse('" + raw + "')"


def understat_html():
    dates = [{
        "id": "match-1",
        "datetime": "2025-01-01 12:00:00",
        "isResult": True,
        "h": {"id": "1", "title": "Atlético"},
        "a": {"id": "2", "title": "Beta"},
        "goals": {"h": "2", "a": "1"},
    }]
    teams = {
        "1": {"id": "1", "title": "Atlético", "history": [{
            "date": "2025-01-01 12:00:00", "h_a": "h",
            "xG": "1.45", "xGA": "0.75", "scored": "2", "missed": "1",
        }]},
        "2": {"id": "2", "title": "Beta", "history": [{
            "date": "2025-01-01 12:00:00", "h_a": "a",
            "xG": "0.85", "xGA": "1.45", "scored": "1", "missed": "2",
        }]},
    }
    return "var datesData = " + js_json(dates) + "; var teamsData = " + js_json(teams) + ";"


class UnderstatParserTests(unittest.TestCase):
    def test_parse_understat_schedule_and_team_match_history(self):
        matches, metadata = dc.parse_understat_html(understat_html(), "La Liga 2024/25")
        self.assertEqual(len(matches), 1)
        match = matches[0]
        self.assertEqual(match["home"], "Atlético")
        self.assertEqual(match["away"], "Beta")
        self.assertEqual(match["home_goals"], 2)
        self.assertEqual(match["away_goals"], 1)
        self.assertAlmostEqual(match["home_xg"], 1.45)
        self.assertAlmostEqual(match["home_xga"], 0.75)
        self.assertAlmostEqual(match["away_xg"], 0.85)
        self.assertAlmostEqual(match["away_xga"], 1.45)
        self.assertEqual(metadata["complete_xg_matches"], 1)

    def test_missing_understat_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            dc.parse_understat_html("<html>no embedded payload</html>", "League")

    def test_unfinished_fixture_is_not_imported(self):
        html = understat_html().replace('"isResult":true', '"isResult":false')
        matches, metadata = dc.parse_understat_html(html, "League")
        self.assertEqual(matches, [])
        self.assertEqual(metadata["valid_results"], 0)


class ProductionModelBacktestTests(unittest.TestCase):
    def make_history(self):
        rows = []
        for day in range(1, 6):
            date = f"2025-01-{day:02d}"
            rows.extend([
                {
                    "date": date, "home": "Alpha", "away": f"Guest{day}",
                    "home_goals": 2, "away_goals": 0, "competition": "League A",
                    "home_xg": 1.8, "home_xga": 0.5, "away_xg": 0.4, "away_xga": 1.7,
                },
                {
                    "date": date, "home": f"Visitor{day}", "away": "Beta",
                    "home_goals": 0, "away_goals": 1, "competition": "League A",
                    "home_xg": 0.3, "home_xga": 1.5, "away_xg": 1.2, "away_xga": 0.7,
                },
            ])
        return rows

    def test_dixon_coles_distribution_is_normalized(self):
        probabilities, rho, max_goals = dc.dixon_coles_probabilities(1.35, 1.1, -0.08)
        self.assertAlmostEqual(sum(probabilities.values()), 1.0, places=12)
        self.assertTrue(all(0 <= value <= 1 for value in probabilities.values()))
        self.assertLessEqual(max_goals, 30)
        self.assertGreaterEqual(rho, -1.0)

    def test_reconstructs_app_formula_from_prior_venue_xg(self):
        rows = self.make_history()
        rows.append({
            "date": "2025-01-06", "home": "Alpha", "away": "Beta",
            "home_goals": 1, "away_goals": 1, "competition": "League A",
            "home_xg": 1.1, "home_xga": 1.2, "away_xg": 1.0, "away_xga": 1.0,
        })
        report = dc.run_dixon_coles_backtest(rows, min_league_matches=10, min_team_xg_matches=5)
        self.assertEqual(report["coverage"]["predicted_matches"], 1)
        prediction = report["predictions"][0]
        self.assertEqual(prediction["prior_league_matches"], 10)
        self.assertEqual(prediction["prior_home_xg_matches"], 5)
        self.assertEqual(prediction["prior_away_xg_matches"], 5)
        self.assertAlmostEqual(prediction["home_xg"], 1.8)
        self.assertAlmostEqual(prediction["away_xga"], 0.7)
        self.assertAlmostEqual(prediction["lambda_home"], 1.26, places=5)
        self.assertAlmostEqual(sum(prediction["probabilities"].values()), 1.0, places=10)
        self.assertEqual(prediction["rho_source"], "provisional_prior_-0.08")
        self.assertTrue(report["model"]["replicates_public_app_js"])
        self.assertFalse(report["model"]["forecast_archive_available"])

    def test_same_day_results_do_not_enter_same_day_model_inputs(self):
        rows = self.make_history()
        rows.extend([
            {
                "date": "2025-01-06", "home": "Aardvark", "away": "Baker",
                "home_goals": 0, "away_goals": 5, "competition": "League A",
                "home_xg": 0.2, "home_xga": 1.0, "away_xg": 1.4, "away_xga": 0.4,
            },
            {
                "date": "2025-01-06", "home": "Alpha", "away": "Beta",
                "home_goals": 1, "away_goals": 1, "competition": "League A",
                "home_xg": 1.1, "home_xga": 1.2, "away_xg": 1.0, "away_xga": 1.0,
            },
            {
                "date": "2025-01-07", "home": "Alpha", "away": "Beta",
                "home_goals": 0, "away_goals": 1, "competition": "League A",
                "home_xg": 0.8, "home_xga": 1.1, "away_xg": 1.2, "away_xga": 0.6,
            },
        ])
        report = dc.run_dixon_coles_backtest(rows, min_league_matches=10, min_team_xg_matches=5)
        jan6 = next(p for p in report["predictions"] if p["date"] == "2025-01-06")
        jan7 = next(p for p in report["predictions"] if p["date"] == "2025-01-07")
        self.assertEqual(jan6["prior_league_matches"], 10)
        self.assertEqual(jan7["prior_league_matches"], 12)
        self.assertEqual(jan6["prior_home_xg_matches"], 5)

    def test_missing_prior_xg_sample_blocks_prediction(self):
        rows = self.make_history()
        for row in rows:
            if row["home"] == "Alpha" and row["date"] == "2025-01-01":
                row["home_xg"] = None
        rows.append({
            "date": "2025-01-06", "home": "Alpha", "away": "Beta",
            "home_goals": 0, "away_goals": 0, "competition": "League A",
        })
        report = dc.run_dixon_coles_backtest(rows, min_league_matches=10, min_team_xg_matches=5)
        self.assertFalse(report["predictions"])
        self.assertEqual(report["coverage"]["skipped_reasons"]["insufficient_home_xg_history"], 1)

    def test_conflicting_duplicate_results_are_excluded(self):
        rows = self.make_history()
        rows.extend([
            {
                "date": "2025-01-06", "home": "Alpha", "away": "Beta",
                "home_goals": 2, "away_goals": 0, "competition": "League A",
                "home_xg": 1.2, "home_xga": 0.9, "away_xg": 0.8, "away_xga": 1.3,
            },
            {
                "date": "2025-01-06", "home": "Alpha", "away": "Beta",
                "home_goals": 0, "away_goals": 2, "competition": "League A",
                "home_xg": 1.2, "home_xga": 0.9, "away_xg": 0.8, "away_xga": 1.3,
            },
        ])
        report = dc.run_dixon_coles_backtest(rows, min_league_matches=10, min_team_xg_matches=5)
        self.assertFalse(report["predictions"])
        self.assertEqual(report["coverage"]["conflicting_fixtures_removed"], 1)


if __name__ == "__main__":
    unittest.main()
