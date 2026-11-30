import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import match_details


class MatchDetailsAnalyticsTests(unittest.TestCase):
    def test_active_details_schema_contains_no_betting_pick(self):
        details = match_details.build_details(
            "Alpha FC",
            "Beta FC",
            recs=[],
            goals={},
            elo_map={},
            league_rho=-0.08,
        )

        self.assertNotIn("pick", details)
        self.assertNotIn("recommended_market", details)
        self.assertIn("intel", details)
        self.assertIn("home_recent", details)
        self.assertIn("away_recent", details)

    def test_active_module_has_no_pick_classifier_or_duplicate_functions(self):
        source = (ROOT / "scripts" / "match_details.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        functions = [
            node.name for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]

        self.assertNotIn("classify_pick", functions)
        self.assertEqual(len(functions), len(set(functions)))


if __name__ == "__main__":
    unittest.main()
