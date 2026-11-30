import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import match_details


class MatchDetailsAnalyticsTests(unittest.TestCase):
    def test_details_are_descriptive_and_contain_no_prediction_fields(self):
        details = match_details.build_details(
            "Alpha FC",
            "Beta FC",
            recs=[],
            goals={},
            elo_map={},
        )

        self.assertNotIn("pick", details)
        self.assertNotIn("recommended_market", details)
        self.assertIn("intel", details)
        self.assertIn("home_recent", details)
        self.assertIn("away_recent", details)
        self.assertNotIn("league_rho", details["intel"])
        self.assertNotIn("confidence", details["intel"])
        self.assertIn("home_ppm", details["intel"])
        self.assertIn("away_ppm", details["intel"])

    def test_active_backend_has_no_probability_calibration_helpers(self):
        source = (ROOT / "scripts" / "match_details.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        functions = [
            node.name for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]

        self.assertNotIn("estimate_league_rho", functions)
        self.assertNotIn("_adj_ppm", functions)
        self.assertNotIn("classify_pick", functions)
        self.assertEqual(len(functions), len(set(functions)))

    def test_active_frontend_has_no_future_match_model_or_betting_ui(self):
        paths = [
            ROOT / "public" / "index.html",
            ROOT / "public" / "app.js",
            ROOT / "public" / "match-details-ui.js",
        ]
        forbidden = re.compile(
            r"QPModel|Dixon[- ]Coles|Poisson|Kelly|Bankroll|"
            r"probabilit[ée]s? de|COMPARAISON PR[ÉE]-MATCH|"
            r"topScores|score-matrix|lambdaHome",
            re.IGNORECASE,
        )
        for path in paths:
            with self.subTest(path=path.name):
                self.assertIsNone(forbidden.search(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
