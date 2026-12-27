import itertools
import json
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from siam.evaluation import arena

from siam.evaluation import tournament
from siam.engine.game import position


class LeagueTests(unittest.TestCase):
    def setUp(self):
        self.players = tournament.entrants(2200)
        self.results = [[a, b, 40, 4, 20] for a, b in itertools.combinations(self.players, 2)]

    def test_camp_and_challenger_are_distinct(self):
        # A first-move win, an opponent-winning push, a win for the next
        # mover and two capped games. Each opening is played both ways.
        def search(net, boards, *args, **kwargs):
            outcomes = {"win": ("end", 0), "own-goal": ("end", 1),
                        "wait": ("next", "win"), "repeat": ("next", "repeat")}
            return [SimpleNamespace(n=np.array([1]), results=[outcomes[b]]) for b in boards]

        with patch("siam.evaluation.arena.openings", return_value=["win", "own-goal", "wait", "repeat"]), \
                patch("siam.evaluation.arena.rules.swap_colours", side_effect=lambda b: b), \
                patch("siam.evaluation.arena.search", side_effect=search):
            winners = arena.duel_games("A", "B")
        self.assertEqual(winners, [0, 0, 1, 1, 1, 1, None, None])
        self.assertEqual(arena.tally(winners), (3, 2, 3))
        self.assertEqual(arena.tally([0, 1, 0, None]), (3, 1, 0))

    def test_published_results(self):
        directory = Path(__file__).resolve().parents[1] / "results"
        report = json.loads((directory / "tournament-02200.json").read_text())
        self.assertEqual(report, tournament.score(2200, report["players"], report["matches"]))
        details = [json.loads(row) for row in (directory / "sides-02200.jsonl").read_text().splitlines()]
        self.assertEqual([r["match"] for r in details], report["matches"])
        for row in details:
            self.assertTrue(set(row["winners"]) <= {0, 1, None})
            self.assertEqual(arena.tally(row["winners"]), tuple(row["match"][2:]))
        top = [s["step"] for s in report["standings"][:4]]
        games = [json.loads(row) for row in (directory / "standard-02200.jsonl").read_text().splitlines()]
        self.assertCountEqual(((g["first"], g["second"]) for g in games), itertools.permutations(top, 2))
        for game in games:
            self.assertEqual(position(game["moves"])[2], game["winner"])
            if game["winner"] is None:
                self.assertEqual(len(game["moves"]), 200)

    def test_round_robin(self):
        result = tournament.score(2200, self.players, self.results)
        self.assertEqual(len(result["matches"]), 28)
        self.assertEqual(sum(row["points"] for row in result["standings"]), 1792)
        for row in result["standings"]:
            self.assertEqual(row["wins"] + row["draws"] + row["losses"], 448)
        self.assertEqual(tournament.entrants(4000, result),
                         self.players[:4] + [2500, 3000, 3500, 4000])

    def test_tied_points(self):
        # Make 1300 beat 1000 head to head, with compensating points vs 1600.
        self.results[0][2:] = [20, 4, 40]
        self.results[1][2:] = [60, 4, 0]
        rows = tournament.score(2200, self.players, self.results)["standings"]
        self.assertEqual(rows[0]["points"], rows[1]["points"])
        self.assertEqual(rows[0]["step"], 1300)

    def test_reject_incomplete_or_duplicate(self):
        for matches in (self.results[:-1], self.results + self.results[:1]):
            with self.assertRaises(ValueError):
                tournament.score(2200, self.players, matches)

    def test_rock_exits_and_board_stays_final(self):
        history = ["enter 2 0", "enter 14 3", "enter-push 2 0", "enter 10 1",
                   "enter-push 2 0", "enter 3 1", "enter-push 2 0",
                   "enter-push 3 0", "enter-push 2 0"]
        board, moves, winner = position(history)
        self.assertEqual(winner, 0)
        self.assertEqual(moves, {})
        self.assertEqual(board.count(1), 2)
        self.assertEqual(board[22], 2)
