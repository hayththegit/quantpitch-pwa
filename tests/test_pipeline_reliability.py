import gzip
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from scripts import fetch_xg, io_utils, team_names


class TeamKeyTests(unittest.TestCase):
    def assertSameClub(self, *names):
        keys = {team_names.team_key(n) for n in names}
        self.assertEqual(len(keys), 1, f"{names} -> {keys}")

    def assertDifferentClubs(self, a, b):
        self.assertNotEqual(team_names.team_key(a), team_names.team_key(b), f"{a} / {b}")

    def test_madrid_clubs_are_not_merged(self):
        self.assertDifferentClubs("Real Madrid", "Atletico Madrid")
        self.assertDifferentClubs("Real Madrid CF", "Club Atlético de Madrid")
        self.assertDifferentClubs("Rayo Vallecano de Madrid", "Real Madrid")

    def test_paris_clubs_are_not_merged(self):
        self.assertDifferentClubs("Paris FC", "Paris Saint-Germain")
        self.assertSameClub("Paris Saint-Germain FC", "Paris Saint Germain", "PSG", "Paris SG")

    def test_sporting_clubs_keep_their_identity(self):
        self.assertDifferentClubs("Sporting CP", "Sporting Braga")
        self.assertDifferentClubs("Sporting CP", "Sporting Gijón")
        self.assertSameClub("Sporting CP", "Sporting Lisbon", "Sp Lisbon")

    def test_source_spellings_converge(self):
        # football-data.org v4 / Understat / Football-Data.co.uk
        self.assertSameClub("Club Atlético de Madrid", "Atletico Madrid", "Ath Madrid")
        self.assertSameClub("FC Bayern München", "Bayern Munich")
        self.assertSameClub("Borussia Mönchengladbach", "Borussia M.Gladbach", "M'gladbach")
        self.assertSameClub("FC Internazionale Milano", "Inter")
        self.assertSameClub("AC Milan", "Milan")
        self.assertSameClub("Olympique Lyonnais", "Lyon")
        self.assertSameClub("Racing Club de Lens", "Lens", "RC Lens")
        self.assertSameClub("RCD Espanyol de Barcelona", "Espanyol", "Espanol")
        self.assertSameClub("Nott'm Forest", "Nottingham Forest FC")

    def test_alias_table_has_no_chain(self):
        for alias, canonical in team_names.ALIASES.items():
            self.assertNotIn(canonical, team_names.ALIASES, alias)

    def test_espanyol_does_not_borrow_barcelona_stats(self):
        pool = {"barcelona": {"x": 1}, "espanyol": {"x": 2}}
        self.assertEqual(fetch_xg._find_in_pool("RCD Espanyol de Barcelona", pool), {"x": 2})

    def test_paris_fc_never_reads_psg_stats(self):
        pool = {"parissaintgermain": {"x": 1}}
        self.assertIsNone(fetch_xg._find_in_pool("Paris FC", pool))


class UnderstatAjaxTests(unittest.TestCase):
    TEAMS = {"1": {"title": "Real Madrid", "history": [
        {"h_a": "h", "xG": "2.0", "xGA": "1.0"},
        {"h_a": "a", "xG": "1.0", "xGA": "0.5"},
    ]}, "2": {"title": "Atletico Madrid", "history": [
        {"h_a": "h", "xG": "1.5", "xGA": "0.5"},
    ]}}

    def _fake_urlopen(self, body: bytes):
        class Resp:
            def __enter__(self_inner):
                return self_inner

            def __exit__(self_inner, *exc):
                return False

            def read(self_inner):
                return body
        return lambda req, timeout=None: Resp()

    def test_ajax_endpoint_with_gzip_is_parsed(self):
        body = gzip.compress(json.dumps({"teams": self.TEAMS, "players": [], "dates": []}).encode())
        with patch.object(fetch_xg.urllib.request, "urlopen", self._fake_urlopen(body)):
            pool = fetch_xg.fetch_understat_pool("La Liga")
        self.assertEqual(set(pool), {"realmadrid", "atleticomadrid"})
        self.assertEqual(pool["realmadrid"]["home_xg"], 2.0)
        self.assertEqual(fetch_xg.UNDERSTAT_STATUS["La Liga"]["method"], "ajax_getLeagueData")
        self.assertEqual(fetch_xg.UNDERSTAT_STATUS["La Liga"]["status"], "available")

    def test_maintenance_page_is_reported_not_hidden(self):
        body = b"<html><body>We will come back soon</body></html>"
        with patch.object(fetch_xg.urllib.request, "urlopen", self._fake_urlopen(body)):
            pool = fetch_xg.fetch_understat_pool("Serie A")
        self.assertEqual(pool, {})
        self.assertEqual(fetch_xg.UNDERSTAT_STATUS["Serie A"]["status"], "payload_not_found")


class AtomicWriteTests(unittest.TestCase):
    def test_failed_write_keeps_previous_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "matches.json")
            io_utils.write_json_atomic(path, {"v": 1})
            with self.assertRaises(TypeError):
                io_utils.write_json_atomic(path, {"v": object()})
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), {"v": 1})
            self.assertEqual(os.listdir(tmp), ["matches.json"])


if __name__ == "__main__":
    unittest.main()
