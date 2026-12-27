import unittest
from unittest.mock import patch

from arena import decision, leaderboard, openings
from play import choose


class Tournament(unittest.TestCase):
    def test_paired_openings(self):
        starts = list(openings())
        self.assertEqual(len(set(starts)), 16)
        self.assertEqual(starts, list(openings()))

    def test_scoring(self):
        self.assertFalse(decision(17, 0, 15, 1500)[0])
        self.assertTrue(decision(16, 4, 12, 1500)[0])
        self.assertEqual(decision(0, 32, 0, 1500), (False, 1500, 1500))

    def test_new_and_existing_games(self):
        rows = [dict(key="a", iteration=4, elo=1500),
                dict(key="b", iteration=12, elo=1600, against="a", opponent_elo=1400)]
        table = dict(scores=leaderboard(rows), champion="b")
        with patch("arena.model", side_effect=lambda key: key):
            self.assertEqual(choose({}, table, None, 0), ("b", 12, "b", 1600))
            old = dict(opponent="a", moves=[])
            self.assertEqual(choose(old, table, None, 0), ("a", 4, "a", 1400))
            with self.assertRaises(KeyError):
                choose(dict(opponent="../../unknown"), table, None, 0)
