"""Cross-check tactical certificates against the unpruned legal move generator."""
import unittest

import numpy as np
import torch

from siam.engine import az
from siam.engine.proof import NATIVE, grades, reference
from siam.engine import rules as r
from siam.training.symmetry import CELL, SOURCE


def trap():
    board = r.initial_board()
    for label in ("enter 2 0", "enter 14 3", "enter-push 2 0", "enter 10 1", "enter-push 2 0"):
        board = r.swap_colours(dict(r.moves(board, 0, 5, az.GEO))[label][1])
    return board


class Solver(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        self.rng = np.random.default_rng(99)

    def test_game_audit(self):
        from siam.evaluation.analyse_game import analyse
        moves = ["enter 2 0", "enter 14 3", "enter-push 2 0", "enter 10 1",
                 "enter-push 2 0", "enter 3 1", "enter-push 2 0",
                 "enter-push 3 0", "enter-push 2 0"]
        result = analyse({"moves": moves})
        self.assertEqual(result["winner"], 0)
        mistake, = result["mistakes"]
        self.assertEqual((mistake["ply"], mistake["proof"]), (6, -4))
        self.assertEqual(set(mistake["alternatives"]), {"enter 21 1", "enter 23 3"})
        with self.assertRaises(ValueError):
            analyse({"moves": moves + ["exit 2"]})

    @unittest.skipUnless(NATIVE, "six-ply tactical check requires native solver")
    def test_six_ply_defence(self):
        # Original board before the southern push from d5. Rhinos to play.
        board = r.swap_colours(r.from_str("..E.....#.e#NwN.#Nw..Ens."))
        moves = dict(r.moves(board, 0, 5, az.GEO))
        before = dict(zip(moves, grades(list(moves.values()), 5)))
        after = dict(zip(moves, grades(list(moves.values()), 6)))
        self.assertEqual(before["push 23 2"], 0)
        self.assertEqual(after["push 23 2"], -6)
        self.assertEqual(after["rotate 18 2"], 0)
        self.assertEqual(sum(v == 0 for v in after.values()), 34)

    def test_defence_both_axes(self):
        b = trap()
        boards = [tuple(CELL[k, np.asarray(b)[SOURCE[k]]].tolist()) for k in range(8)]
        moves = dict(r.moves(b, 0, 5, az.GEO))
        self.assertEqual(reference(moves["enter 3 1"][1], 4), -4)
        for label in ["enter 21 1", "enter 23 3"]:
            self.assertEqual(reference(moves[label][1], 4), 0)
        roots = az.search(az.Net(16, 1), boards, "cpu", 8, self.rng)
        for root in roots:
            self.assertLessEqual(len(root.allowed), 2)
            for i in np.flatnonzero(root.n):
                self.assertGreaterEqual(reference(root.results[i][1], 4), 0)
            self.assertGreater(root.total, 0)

    def test_solver_overrides_previous_favourite(self):
        node = az.Node(r.initial_board(), np.zeros(az.ACTIONS))
        node.n[0] = 100
        az.backup([(node, 0)], 1., 3)
        self.assertEqual(node.edges[0], -4)
        self.assertEqual(node.proven, 0)
        az.backup([(node, 2)], -1., -2)
        node.finish()
        self.assertEqual(node.proven, 3)
        self.assertEqual(node.n.argmax(), 2)
        self.assertEqual(node.n[0], 0)

    def test_loss_requires_every_move(self):
        node = az.Node(r.initial_board(), np.zeros(az.ACTIONS))
        node.edges[:-1] = -2
        node.refresh()
        self.assertEqual(node.proven, 0)
        az.backup([(node, len(node.n)-1)], 1., 3)
        self.assertEqual(node.proven, -4)
        self.assertEqual(node.allowed.tolist(), [len(node.n)-1])

    @unittest.skipUnless(NATIVE, "build siam_proof to compare native and Python engines")
    def test_crosscheck(self):
        boards = [trap()]
        for _ in range(100):
            cells = [1] * 3 + list(self.rng.integers(2, 6, 5)) + list(self.rng.integers(6, 10, 5))
            cells += [0] * 12
            self.rng.shuffle(cells)
            boards.append(tuple(map(int, cells)))
        outcomes = [("board", b) for b in boards]
        for depth in (2, 3, 4, 5):
            expected = [reference(b, depth) for b in boards]
            np.testing.assert_array_equal(grades(outcomes, depth), expected)

    def test_data_against_old_network(self):
        report = {}
        samples, stats = az.selfplay(az.Net(16, 1), "cpu", 4, 4, 4, self.rng, report=report,
                                     opponent=az.Net(16, 1), opponent_side=0, diversify=False)
        self.assertEqual(sum(stats), 4)
        self.assertEqual(len(samples), 8)
        self.assertFalse(any(b == r.initial_board() for b, *_ in samples))
        for _, _, p, _ in samples:
            self.assertAlmostEqual(p.sum(), 1, places=5)
