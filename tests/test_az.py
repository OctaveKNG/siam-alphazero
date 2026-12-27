import unittest

import numpy as np
import torch

from siam.engine import az
from siam.engine import rules as r
from siam.training.train import batch, update


class Tests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        self.rng = np.random.default_rng(42)

    def test_openings(self):
        moves = dict(r.moves(r.initial_board(), 0, 5, az.GEO))
        self.assertEqual(len(moves), 64)
        self.assertIn("enter 2 0", moves)
        self.assertIn("enter 22 2", moves)

    def test_force(self):
        def moves(row):
            return dict(r.moves(r.from_str(row + "." * 20), 0, 5, az.GEO))
        self.assertNotIn("push 0 1", moves("Ew..."))
        self.assertNotIn("push 0 1", moves("E##.."))
        self.assertIn("push 0 1", moves("Ee##."))
        self.assertIn("enter-push 0 0", moves("N...."))
        self.assertIn("enter-push 0 1", moves("N...."))
        self.assertIn("exit 0", moves("N...."))

    def test_terminal_sign(self):
        class Fixed(torch.nn.Module):
            def forward(self, boards):
                logits = torch.zeros(len(boards), az.ACTIONS)
                logits[:, az.action("push 2 1")] = 100
                return logits, torch.zeros(len(boards))

        boards = [r.from_str(row + "." * 20) for row in ("..Ee#", "..En#")]
        roots = az.search(Fixed(), boards, "cpu", 1, self.rng, noise=False)
        self.assertEqual(roots[1].w.sum(), 1)
        # Giving the opponent the rock is now rejected at the root, even
        # with an overwhelming logit. Check its backup separately.
        losing = roots[0].ids.tolist().index(az.action("push 2 1"))
        self.assertEqual(roots[0].n[losing], 0)
        az.backup([(roots[0], losing)], 1)
        self.assertEqual(roots[0].w[losing], -1)

    def test_actions(self):
        board = r.initial_board()
        for _ in range(500):
            moves = r.moves(board, 0, 5, az.GEO)
            ids = {az.action(m) for m, _ in moves}
            self.assertEqual(len(ids), len(moves))
            self.assertTrue(0 <= min(ids) <= max(ids) < az.ACTIONS)
            kind, b = moves[self.rng.integers(len(moves))][1]
            board = r.initial_board() if kind == "end" else r.swap_colours(b)

    def test_training(self):
        net = az.Net(16, 1)
        data, stats = az.selfplay(net, "cpu", 3, 5, 2, self.rng)
        self.assertEqual(stats, [0, 0, 3])
        self.assertEqual(len(data), 6)
        for _, _, p, z in data:
            self.assertAlmostEqual(float(p.sum()), 1, places=5)
            self.assertEqual(z, 0)
        old = net.body[0].weight.detach().clone()
        loss = update(net, torch.optim.AdamW(net.parameters()), batch(data, 4, self.rng, "cpu"))
        self.assertTrue(torch.isfinite(loss).all())
        self.assertFalse(torch.equal(old, net.body[0].weight))
