import unittest

import numpy as np
import torch

from siam.engine import az
from siam.engine import rules as r
from siam.engine.tactics import can_eject, candidates
from siam.training.train import update_budget


class TrainingTests(unittest.TestCase):
    def test_ejection_agrees_with_reference(self):
        rng = np.random.default_rng(2026)
        positions = [r.from_str(row + "." * 20) for row in
                     ("#wwww", "#WNNN", "#Ww.w", "##WW.", "#eE..", "EeEW#")]
        for _ in range(1500):
            cells = [1] * 3 + list(rng.integers(2, 6, 5)) + list(rng.integers(6, 10, 5))
            cells += [0] * 12
            rng.shuffle(cells)
            positions.append(tuple(map(int, cells)))
        for board in positions:
            for p in (0, 1):
                expected = any(result == ("end", p) for _, result in r.moves(board, p, 5, az.GEO))
                self.assertEqual(can_eject(board, p), expected, (board, p))

    def test_defence_even_with_hostile_prior(self):
        # Rhino at d1 threatens to eject e1. Reserve entry on d1 displaces it.
        board = r.from_str("...e#" + "." * 20)
        moves = dict(r.moves(board, 0, 5, az.GEO))
        ids = candidates(list(moves.values()))
        self.assertTrue(ids)
        for i in ids:
            _, b = list(moves.values())[i]
            self.assertFalse(any(o == ("end", 1) for _, o in r.moves(b, 1, 5, az.GEO)))
        self.assertNotIn(list(moves).index("enter 0 0"), ids)
        logits = np.zeros(az.ACTIONS)
        logits[az.action("enter 0 0")] = 1000
        root = az.Node(board, logits)
        root.protect()
        self.assertIn(root.select(1.5), ids)
        self.assertAlmostEqual(root.p.sum(), 1.)

    def test_actual_training_targets(self):
        torch.set_num_threads(1)
        rng = np.random.default_rng(2)
        report = {}
        examples, stats = az.selfplay(az.Net(16, 1), "cpu", 8, 4, 3, rng, report=report)
        self.assertEqual(sum(report["standard"]), 4)
        self.assertEqual(sum(report["varied"]), 4)
        self.assertEqual(sum(stats), 8)
        self.assertEqual(len(examples), report["standard_length"] + report["varied_length"])
        self.assertEqual(sum(b == r.initial_board() for b, *_ in examples), 4)
        for _, _, policy, value in examples:
            self.assertAlmostEqual(policy.sum(), 1, places=6)
            self.assertIn(value, (-1, 0, 1))

    def test_budget(self):
        self.assertEqual(update_budget(352, 128, 32), 5)
        self.assertEqual(update_budget(6000, 128, 32), 32)
        self.assertEqual(update_budget(1, 128, 32), 1)
