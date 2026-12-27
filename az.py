"""Policy/value model and PUCT batched across independent games."""
from functools import lru_cache

import numpy as np
import torch
from torch import nn

import siam_rules as rules

GEO = rules.Geometry()
ACTIONS = 33 * 25


@lru_cache(None)
def action(label):
    kind, square, *args = label.split()
    s = int(square)
    if kind == "move":
        d = GEO.step[s].index(int(args[0]))
        channel = 17 + 4 * d + int(args[1])
    elif kind == "exit":
        channel = 16
    else:
        channel = {"enter": 0, "enter-push": 4, "rotate": 8, "push": 12}[kind] + int(args[0])
    return channel * 25 + s


class Block(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.GroupNorm(8, width), nn.ReLU(),
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.GroupNorm(8, width))

    def forward(self, x):
        return torch.relu(x + self.layers(x))


class Net(nn.Module):
    def __init__(self, width=64, blocks=5):
        super().__init__()
        self.body = nn.Sequential(
            nn.Conv2d(10, width, 3, padding=1, bias=False),
            nn.GroupNorm(8, width), nn.ReLU(),
            *(Block(width) for _ in range(blocks)))
        self.policy = nn.Sequential(nn.Conv2d(width, 33, 1), nn.Flatten())
        self.value = nn.Sequential(
            nn.Conv2d(width, 8, 1), nn.ReLU(), nn.Flatten(),
            nn.Linear(200, 64), nn.ReLU(), nn.Linear(64, 1), nn.Tanh())

    def forward(self, boards):
        x = nn.functional.one_hot(boards.long(), 10).transpose(1, 2)
        h = self.body(x.reshape(-1, 10, 5, 5).float())
        return self.policy(h), self.value(h).flatten()


class Node:
    # Player to move is always colour 0.
    def __init__(self, board, logits):
        moves = rules.moves(board, 0, 5, GEO)
        self.ids = np.array([action(m) for m, _ in moves], dtype=np.int16)
        self.results = [r for _, r in moves]
        scores = logits[self.ids]
        self.p = np.exp(scores - scores.max())
        self.p /= self.p.sum()
        self.n = np.zeros(len(moves), dtype=np.int32)
        self.w = np.zeros(len(moves))
        self.children = {}
        self.total = 0
        self.win = next((i for i, r in enumerate(self.results) if r == ("end", 0)), None)

    def select(self, c):
        if self.win is not None:
            return self.win
        q = self.w / np.maximum(1, self.n)
        return int(np.argmax(q + c * np.sqrt(1 + self.total) * self.p / (1 + self.n)))


@torch.inference_mode()
def evaluate(net, boards, device):
    x = torch.as_tensor(np.asarray(boards, dtype=np.uint8), device=device)
    logits, values = net(x)
    return logits.float().cpu().numpy(), values.float().cpu().numpy()


def backup(path, value):
    for node, i in reversed(path):
        value = -value
        node.w[i] += value
        node.n[i] += 1
        node.total += 1


def search(net, boards, device, simulations, rng, c=1.5, noise=True):
    logits, _ = evaluate(net, boards, device)
    roots = [Node(b, l) for b, l in zip(boards, logits)]
    if noise:
        for root in roots:
            root.p = .75 * root.p + .25 * rng.dirichlet([.15] * len(root.p))
    for _ in range(simulations):
        leaves, paths = [], []
        for node in roots:
            path = []
            while True:
                i = node.select(c)
                path.append((node, i))
                kind, result = node.results[i]
                if kind == "end":
                    # Value for next player, including pushes that lose immediately.
                    backup(path, 1 if result == 1 else -1)
                    break
                if i not in node.children:
                    leaves.append(rules.swap_colours(result))
                    paths.append(path)
                    break
                node = node.children[i]
        if leaves:
            logits, values = evaluate(net, leaves, device)
            for path, board, l, v in zip(paths, leaves, logits, values):
                parent, i = path[-1]
                parent.children[i] = Node(board, l)
                backup(path, float(v))
    return roots


def selfplay(net, device, games, simulations, limit, rng, explore=20):
    net.eval()
    active = [(rules.initial_board(), []) for _ in range(games)]
    samples, stats = [], [0, 0, 0]
    for ply in range(limit):
        roots = search(net, [b for b, _ in active], device, simulations, rng)
        remaining = []
        for (board, history), root in zip(active, roots):
            policy = (root.n / simulations).astype(np.float32)
            history.append((board, root.ids, policy))
            i = rng.choice(len(policy), p=policy) if ply < explore else root.n.argmax()
            kind, outcome = root.results[i]
            if kind != "end" and ply + 1 < limit:
                remaining.append((rules.swap_colours(outcome), history))
                continue
            winner = (ply % 2) ^ outcome if kind == "end" else 2
            stats[winner] += 1
            for t, state in enumerate(history):
                z = 0 if winner == 2 else (1 if t % 2 == winner else -1)
                samples.append((*state, z))
        active = remaining
        del roots
        if not active:
            break
    return samples, stats

