import unittest

import numpy as np

from siam.engine.az import GEO, action
from siam.engine import rules as r
from siam.training.symmetry import ACTION, CELL, SOURCE, augment


def transform(board, k):
    return tuple(CELL[k, np.asarray(board)[SOURCE[k]]].tolist())


class Symmetries(unittest.TestCase):
    def test_policies(self):
        for row in ACTION:
            np.testing.assert_array_equal(np.sort(row), np.arange(825))
        rng = np.random.default_rng(42)
        boards = rng.integers(10, size=(8, 25), dtype=np.uint8)
        policy = rng.random((8, 825), dtype=np.float32)
        policy[:, ::3] = -1
        b, p = augment(boards, policy, np.arange(8))
        for k in range(8):
            np.testing.assert_array_equal(b[k], transform(boards[k], k))
            np.testing.assert_array_equal(p[k, ACTION[k]], policy[k])

    def test_rules_commute(self):
        rng = np.random.default_rng(42)
        board = r.initial_board()
        kinds = set()
        for _ in range(100):
            moves = r.moves(board, 0, 5, GEO)
            kinds.update(label.split()[0] for label, _ in moves)
            for k in range(8):
                legal = {action(m): outcome for m, outcome in r.moves(transform(board, k), 0, 5, GEO)}
                self.assertEqual(len(moves), len(legal))
                for label, (kind, result) in moves:
                    expected = result if kind == "end" else transform(result, k)
                    self.assertEqual(legal[ACTION[k, action(label)]], (kind, expected))
            kind, result = moves[rng.integers(len(moves))][1]
            board = r.initial_board() if kind == "end" else r.swap_colours(result)
        self.assertEqual(kinds, {"enter", "enter-push", "rotate", "push", "move", "exit"})
