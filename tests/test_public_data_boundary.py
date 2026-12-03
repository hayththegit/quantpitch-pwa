import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_KEYS = {
    "pick", "recommended_market", "probabilities", "prediction",
    "predictions", "signal", "league_rho", "confidence", "conf_label",
    "elo_diff", "home_adj_ppm", "away_adj_ppm",
}


def find_forbidden_keys(value, path="$", found=None):
    found = found if found is not None else []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                found.append(f"{path}.{key}")
            find_forbidden_keys(child, f"{path}.{key}", found)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            find_forbidden_keys(child, f"{path}[{index}]", found)
    return found


class PublicDataBoundaryTests(unittest.TestCase):
    def test_published_match_snapshot_contains_no_legacy_predictive_fields(self):
        path = ROOT / "public" / "data" / "matches.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertIsInstance(payload.get("matches"), list)
        self.assertGreater(len(payload["matches"]), 0)
        self.assertEqual(find_forbidden_keys(payload), [])

    def test_legacy_settlement_artifacts_are_retained_outside_public_root(self):
        archive = ROOT / "archive" / "legacy"
        expected = {"picks_history.json", "settlement.json"}
        self.assertEqual({path.name for path in archive.glob("*.json")}, expected)
        for name in expected:
            with self.subTest(name=name):
                self.assertTrue((archive / name).is_file())
                self.assertFalse((ROOT / "public" / "data" / name).exists())

    def test_service_worker_does_not_cache_legacy_artifacts_and_rotates_cache(self):
        source = (ROOT / "public" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("quantpitch-v21-descriptive-data-cleanup", source)
        self.assertNotIn("picks_history.json", source)
        self.assertNotIn("settlement.json", source)
        self.assertIn("key.startsWith('quantpitch-') && key !== CACHE_NAME", source)


if __name__ == "__main__":
    unittest.main()