import unittest
from unittest.mock import patch

from scripts import fetch_xg, fetch_teams_intel, match_details


class MatchDataProvenanceTests(unittest.TestCase):
    def test_ambiguous_team_names_are_not_matched_to_arbitrary_clubs(self):
        pool = {"northrovers": {"home_xg": 1.2}, "southrovers": {"home_xg": 1.8}}
        self.assertIsNone(fetch_xg._find_in_pool("Rovers FC", pool))
        key = match_details.match_key("United", ["manchesterunited", "newcastleunited"])
        self.assertEqual(key, "united")

    def test_shot_proxy_is_never_used_as_observed_xg(self):
        csv_pool = {
            "alpha": {
                "home_shot_based_proxy": 1.73,
                "home_sample_matches": 8,
                "source": "Football-Data.co.uk",
                "metric_type": "shot_based_scoring_proxy_not_xg",
            }
        }
        metrics = fetch_xg._fixture_metrics(
            "Alpha FC", "Beta FC", csv_pool, {}, None, None,
            {"source": "Football-Data.co.uk", "available": False, "matches": 0},
            "ESPN Scoreboard", "fixture-1",
        )

        self.assertIsNone(metrics["home_xg"])
        self.assertIsNone(metrics["home_xga"])
        self.assertIsNone(metrics["away_xg"])
        self.assertIsNone(metrics["away_xga"])
        self.assertEqual(metrics["estimated_metrics"]["home_shot_based_scoring_proxy"], 1.73)
        self.assertEqual(metrics["estimated_metrics"]["metric_type"], "shot_based_scoring_proxy_not_xg")
        self.assertIn("home_observed_xg_missing", metrics["quality_flags"])
        self.assertIn("league_home_baseline_missing", metrics["quality_flags"])
        self.assertEqual(metrics["stats_mode"], "missing")

    def test_understat_parser_uses_observed_history_without_league_prior(self):
        import json
        teams = {
            "1": {
                "title": "Alpha FC",
                "history": [
                    {"h_a": "h", "xG": "1.5", "xGA": "0.7"},
                    {"h_a": "h", "xG": "1.1", "xGA": "0.9"},
                    {"h_a": "a", "xG": "0.8", "xGA": "1.4"},
                    {"h_a": "a", "xG": None, "xGA": "1.0"},
                ],
            }
        }
        html = "teamsData = JSON.parse('" + json.dumps(teams, separators=(",", ":")) + "')"
        with patch.object(fetch_xg, "http_get_text", return_value=html):
            pool = fetch_xg.fetch_understat_pool("Premier League")

        self.assertEqual(pool["alpha"]["home_xg"], 1.3)
        self.assertEqual(pool["alpha"]["home_xga"], 0.8)
        self.assertEqual(pool["alpha"]["home_matches"], 2)
        self.assertEqual(pool["alpha"]["away_xg"], 0.8)
        self.assertEqual(pool["alpha"]["away_matches"], 1)
        self.assertEqual(pool["alpha"]["source"], "Understat")

    def test_understat_metrics_keep_source_and_venue_sample_counts(self):
        understat = {
            "alpha": {
                "home_xg": 1.42, "home_xga": 0.81, "home_matches": 12,
                "away_xg": 1.05, "away_xga": 1.21, "away_matches": 10,
                "source": "Understat", "season": 2026,
            },
            "beta": {
                "home_xg": 1.11, "home_xga": 1.31, "home_matches": 9,
                "away_xg": 1.27, "away_xga": 1.02, "away_matches": 11,
                "source": "Understat", "season": 2026,
            },
        }
        metrics = fetch_xg._fixture_metrics(
            "Alpha FC", "Beta FC", {}, understat, 1.51, 1.19,
            {"source": "Football-Data.co.uk", "available": True, "matches": 250, "division": "E0"},
            "ESPN Scoreboard", "fixture-2",
        )

        self.assertEqual(metrics["home_xg"], 1.42)
        self.assertEqual(metrics["away_xg"], 1.27)
        self.assertEqual(metrics["stats_mode"], "observed_understat")
        self.assertEqual(metrics["data_provenance"]["team_metrics"]["home"]["sample_matches"], 12)
        self.assertEqual(metrics["data_provenance"]["team_metrics"]["away"]["sample_matches"], 11)
        self.assertEqual(metrics["league_home"], 1.51)

    def test_small_observed_xg_samples_are_flagged(self):
        understat = {
            "alpha": {"home_xg": 1.2, "home_xga": 0.9, "home_matches": 2, "source": "Understat", "season": 2026},
            "beta": {"away_xg": 1.0, "away_xga": 1.1, "away_matches": 3, "source": "Understat", "season": 2026},
        }
        metrics = fetch_xg._fixture_metrics(
            "Alpha FC", "Beta FC", {}, understat, 1.5, 1.2,
            {"source": "Football-Data.co.uk", "available": True, "matches": 200},
            "ESPN Scoreboard", "fixture-low-sample",
        )
        self.assertIn("home_observed_xg_low_sample", metrics["quality_flags"])
        self.assertIn("away_observed_xg_low_sample", metrics["quality_flags"])

    def test_csv_without_shot_columns_does_not_invent_proxy_or_baseline(self):
        csv_text = "HomeTeam,AwayTeam,FTHG,FTAG\nAlpha FC,Beta FC,2,1\nGamma FC,Delta FC,1.5,0\n"
        with patch.object(fetch_xg, "http_get_text", return_value=csv_text):
            pool, league_home, league_away, metadata = fetch_xg.load_fd_csv_stats("E0", ["2627"])

        self.assertEqual(league_home, 2.0)
        self.assertEqual(league_away, 1.0)
        self.assertIsNone(pool["alpha"]["home_shot_based_proxy"])
        self.assertIsNone(pool["beta"]["away_shot_based_proxy"])
        self.assertEqual(metadata["matches"], 1)
        self.assertEqual(metadata["rows_received"], 2)
        self.assertEqual(metadata["invalid_rows"], 1)
        self.assertTrue(metadata["available"])

    def test_invalid_dates_remain_missing(self):
        self.assertIsNone(match_details.parse_dt(""))
        self.assertIsNone(match_details.parse_dt("not-a-date"))
        self.assertIsNotNone(match_details.parse_dt("30/11/2026"))

    def test_history_loader_reports_source_coverage_and_skips_invalid_dates(self):
        csv_text = "Date,HomeTeam,AwayTeam,FTHG,FTAG\nnot-a-date,Alpha FC,Beta FC,1,0\n30/11/2026,Alpha FC,Beta FC,0,0\n30/11/2026,Alpha FC,Beta FC,1.5,0\n"
        with patch("scripts.match_details.urllib.request.urlopen", return_value=__import__("io").BytesIO(csv_text.encode("utf-8"))):
            records, goals, metadata = match_details.load_history_with_metadata("E0", ["2627"])

        self.assertEqual(len(records), 1)
        self.assertEqual(metadata["valid_matches"], 1)
        self.assertEqual(metadata["invalid_dates"], 1)
        self.assertEqual(metadata["invalid_scores"], 1)
        self.assertEqual(metadata["status"], "available")
        self.assertEqual(goals["alphafc"]["played"], 1)
        self.assertEqual(goals["alphafc"]["scored"], 0)

    def test_history_loader_reports_schema_mismatch(self):
        csv_text = "unexpected,columns\nfoo,bar\n"
        with patch("scripts.match_details.urllib.request.urlopen", return_value=__import__("io").BytesIO(csv_text.encode("utf-8"))):
            records, goals, metadata = match_details.load_history_with_metadata("E0", ["2627"])
        self.assertEqual(records, [])
        self.assertEqual(goals, {})
        self.assertEqual(metadata["status"], "schema_mismatch")
        self.assertEqual(len(metadata["schema_mismatches"]), 1)

    def test_zero_zero_score_is_not_treated_as_missing(self):
        _, _, _, _, home_goals, away_goals, _ = match_details._rec_info(
            {"h": "Alpha FC", "a": "Beta FC", "hg": 0, "ag": 0}, ()
        )
        self.assertEqual((home_goals, away_goals), (0, 0))

    def test_missing_score_is_not_coerced_to_zero_zero(self):
        _, _, _, _, home_goals, away_goals, _ = match_details._rec_info(
            {"h": "Alpha FC", "a": "Beta FC"}, ()
        )
        self.assertIsNone(home_goals)
        self.assertIsNone(away_goals)

    def test_insufficient_history_does_not_create_default_rho(self):
        self.assertIsNone(match_details.estimate_league_rho([]))
        self.assertIsNone(match_details.estimate_league_rho([{"h": "A", "a": "B", "score": "1-0"}] * 12))

    def test_missing_elo_and_history_stay_missing(self):
        intel = match_details.compute_intel(
            "Alpha FC", "Beta FC",
            {"m": 0}, {"m": 0}, [], [], {"n": 0, "over25": 0, "btts": 0},
            {"n": 0, "over25": 0, "btts": 0}, elo_map={}, rho=None,
        )
        self.assertIsNone(intel["home_elo"])
        self.assertIsNone(intel["away_elo"])
        self.assertIsNone(intel["elo_diff"])
        self.assertIsNone(intel["home_ppm"])
        self.assertIsNone(intel["home_adj_ppm"])
        self.assertIsNone(intel["league_rho"])
        self.assertIsNone(intel["confidence"])

    def test_club_profiles_do_not_invent_missing_statistics(self):
        clubs = fetch_teams_intel.build_clubs_from_matches([
            {"league": "Test League", "home": "Alpha FC", "away": "Beta FC", "details": {}}
        ])
        alpha = next(club for club in clubs.values() if club["team"] == "Alpha FC")
        self.assertIsNone(alpha["elo"])
        self.assertIsNone(alpha["adj_ppm"])
        self.assertIsNone(alpha["gf_pg"])
        self.assertIsNone(alpha["ga_pg"])
        self.assertIsNone(alpha["over25_pct"])
        self.assertFalse(alpha["has_history"])

    def test_unavailable_elo_has_explicit_missing_source(self):
        self.assertEqual(
            fetch_teams_intel.resolve_club_elo("Alpha FC", "Test League", {}, {}),
            (None, "missing"),
        )


if __name__ == "__main__":
    unittest.main()
