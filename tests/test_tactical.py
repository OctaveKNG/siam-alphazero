"""Checks for bounded attacks, avoidable threats and the reported move choices."""
import json
from pathlib import Path
import tempfile
import unittest

import torch

from siam.engine import az, rules
from siam.engine.game import position
from siam.evaluation import puzzles, tactical
from siam.paths import ROOT


def built():
    try:
        puzzles.oracle()
        return True
    except RuntimeError:
        return False


class TacticalCases(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)

    def test_normalization_and_recorded_choices(self):
        path = ROOT / "results/tactics/positions.jsonl"
        with path.open(encoding="utf-8") as f:
            first = json.loads(next(f))
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.jsonl"
            sample.write_text(json.dumps(first) + "\n", encoding="utf-8")
            self.assertEqual(list(tactical.read_cases([sample])), [first])
            with self.assertRaises(ValueError):
                list(tactical.read_cases([sample, sample]))
            first["picks"]["31614"][0] = "illegal"
            sample.write_text(json.dumps(first), encoding="utf-8")
            with self.assertRaises(ValueError):
                list(tactical.read_cases([sample]))

    def test_policy_and_game_choose_legal_moves(self):
        net = az.Net(16, 1).eval()
        moves = ["enter 2 0", "enter-push 2 0", "enter 0 0", "push 2 0",
                 "rotate 0 1", "push 7 0", "rotate 0 2"]
        board, legal, _ = position(moves)
        # Rhinos can push here, but the elephant would get the win.
        self.assertEqual(legal["push 12 0"], ("end", 0))
        normalized = rules.swap_colours(board)
        for sims in (0, 32):
            label, = tactical.choose(net, [normalized], sims)
            self.assertIn(label, legal)
            if sims:
                self.assertNotEqual(label, "push 12 0")

    def test_score_all_valid_answers_and_depths(self):
        cases = [{"kind": "attack", "depth": 3, "answers": ["a", "b"]},
                 {"kind": "defence", "depth": 5, "answers": ["c"]}]
        self.assertEqual(tactical.summary(cases, ["b", "d"]), "A3=1/1 D5=0/1")
        with self.assertRaises(ValueError):
            tactical.summary(cases, ["b"])

    @unittest.skipUnless(built(), "Build the benchmark library to check exact labels")
    def test_forced_attack_and_defence(self):
        for text, kind, depth, answers in [
            ("...n....N..##n....E....#.", "attack", 3, ["rotate 18 0"]),
            ("......#...eeS##.S..S.s...", "attack", 5, ["rotate 12 1"]),
            ("s#WNw..e.W.#S#...s.......", "attack", 7, ["move 9 14 3"]),
            ("..S#W...s..##s....s....s.", "defence", 1, ["enter-push 4 3", "push 4 3"]),
            ("s.#sw...e..#s#....E.N.S.N", "defence", 5, ["enter-push 2 0"]),
            ("Ee#...E....S##...se...Ss.", "defence", 7, ["move 6 7 2", "rotate 11 1"]),
        ]:
            with self.subTest(kind=kind, depth=depth):
                board = rules.from_str(text)
                self.assertEqual(puzzles.make_case(board, kind, depth)["answers"], answers)
                if depth > 1:
                    self.assertIsNone(puzzles.make_case(board, kind, depth - 2))

    @unittest.skipUnless(built(), "Build the benchmark library to check exact labels")
    def test_quantifiers_against_python_rules(self):
        boards = [rules.from_str("...n....N..##n....E....#."), rules.initial_board(),
                  rules.from_str("..S#W...s..##s....s....s.")]
        for depth in (1, 3):
            expected = [rules.win_within(b, depth, 5, az.GEO, {}) for b in boards]
            self.assertEqual(list(puzzles.forced(boards, 0, depth)), expected)
        self.assertEqual(list(puzzles.forced(boards, 1, 2)),
                         [rules.loss_within(b, 2, 5, az.GEO, {}) for b in boards])

    @unittest.skipUnless(built(), "Build the benchmark library to generate puzzles")
    def test_generation_balances_both_sides(self):
        cases = list(puzzles.generate(9811, 2, 3))
        self.assertEqual(len(cases), 8)
        self.assertEqual(len({puzzles.canonical(rules.from_str(c["board"])) for c in cases}), 8)
        self.assertEqual({(c["kind"], c["depth"], len(c["moves"]) % 2) for c in cases},
                         {(k, d, p) for k in ("attack", "defence") for d in (1, 3) for p in (0, 1)})
