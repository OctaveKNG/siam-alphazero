import json
from pathlib import Path
import tempfile
import unittest

from siam.evaluation import arena
from siam.web import server as play
from unittest.mock import patch

from siam.evaluation.arena import promoted, leaderboard, openings
from siam.web.server import choose


class Tournament(unittest.TestCase):
    def test_paired_openings(self):
        starts = list(openings())
        self.assertEqual(len(set(starts)), 32)
        self.assertEqual(starts, list(openings()))

    def test_live_ranking_from_disk(self):
        with tempfile.TemporaryDirectory() as path, patch.object(arena, "STORE", Path(path)):
            self.assertEqual(play.ranking(), {})
            row = dict(key="a", champion="a", iteration=4, elo=1500)
            (arena.STORE / "result-000000.json").write_text(json.dumps(row))
            self.assertEqual(play.ranking()["scores"]["a"]["iteration"], 4)
            self.assertEqual(play.ranking()["champion"], "a")

    def test_scoring(self):
        self.assertFalse(promoted(17, 0, 15))
        self.assertTrue(promoted(16, 4, 12))
        self.assertFalse(promoted(0, 32, 0))

    def test_rating_uses_all_games(self):
        rows = [dict(key="a", iteration=4, elo=1500),
                dict(key="b", iteration=12, elo=1500, against="a", wins=32, draws=0, losses=0),
                dict(key="c", iteration=15, elo=1500, against="b", wins=16, draws=0, losses=16)]
        ranks = leaderboard(rows)
        self.assertGreater(ranks["c"]["elo"], ranks["a"]["elo"])
        self.assertLess(ranks["a"]["elo"], 1500)
        self.assertNotEqual(list(openings(1)), list(openings(2)))

    def test_new_and_existing_games(self):
        rows = [dict(key="a", iteration=4, elo=1500),
                dict(key="b", iteration=12, elo=1600, against="a", opponent_elo=1400)]
        table = dict(scores=leaderboard(rows), champion="b")
        with patch("siam.evaluation.arena.model", side_effect=lambda key: key):
            self.assertEqual(choose({}, table, None, 0), ("b", 12, "b", 1600))
            old = dict(opponent="a", moves=[])
            self.assertEqual(choose(old, table, None, 0), ("a", 4, "a", 1400))
            with self.assertRaises(KeyError):
                choose(dict(opponent="../../unknown"), table, None, 0)
