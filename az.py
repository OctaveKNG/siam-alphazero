"""Policy/value model and PUCT batched across independent games."""
from functools import lru_cache

import numpy as np
import torch
from torch import nn

import siam_rules as rules
from tactics import candidates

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
        self.allowed = None
        self.refuted = np.zeros(len(moves), dtype=bool)
        self.win = next((i for i, r in enumerate(self.results) if r == ("end", 0)), None)

    def protect(self):
        self.allowed = np.asarray(candidates(self.results))
        weights = self.p[self.allowed].astype(np.float64)
        self.p = np.zeros(len(self.results))
        self.p[self.allowed] = (weights + 1e-8) / (weights.sum() + len(weights)*1e-8)

    def select(self, c):
        if self.win is not None:
            return self.win
        q = self.w / np.maximum(1, self.n)
        scores = q + c * np.sqrt(1 + self.total) * self.p / (1 + self.n)
        if self.allowed is not None:
            return int(self.allowed[np.argmax(scores[self.allowed])])
        if self.refuted.any() and not self.refuted.all():
            scores[self.refuted] = -np.inf
        return int(np.argmax(scores))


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
    for root in roots:
        root.protect()
        if noise:
            ids = root.allowed
            root.p[ids] = .65 * root.p[ids] + .25 * rng.dirichlet([.15] * len(ids)) + .10 / len(ids)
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
                    if result == 1:
                        node.refuted[i] = True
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
                child = parent.children[i] = Node(board, l)
                if child.win is not None:
                    parent.refuted[i] = True
                    backup(path, 1.)
                else:
                    backup(path, float(v))
    return roots


def starting_board(rng, plies):
    # Even-length prefixes keep the first player on move. Never train on
    # a random opening as though its moves were chosen by the expert.
    board = rules.initial_board()
    for _ in range(plies):
        results = [r for _, r in rules.moves(board, 0, 5, GEO)]
        kind, b = results[rng.choice(candidates(results))]
        if kind == "end":
            return rules.initial_board()
        board = rules.swap_colours(b)
    return board


def selfplay(net, device, games, simulations, limit, rng, explore=20,
             diversify=True, report=None):
    net.eval()
    prefixes = [0 if not diversify or i % 2 == 0 else int(rng.choice([2, 4, 6]))
                for i in range(games)]
    active = [(starting_board(rng, k), [], bool(k)) for k in prefixes]
    if report is not None:
        report.update(standard=[0, 0, 0], varied=[0, 0, 0], standard_length=0, varied_length=0)
    samples, stats = [], [0, 0, 0]
    for ply in range(limit):
        roots = search(net, [b for b, _, _ in active], device, simulations, rng)
        remaining = []
        for (board, history, varied), root in zip(active, roots):
            policy = (root.n / simulations).astype(np.float32)
            history.append((board, root.ids, policy))
            if ply < explore:
                play = policy.astype(np.float64)
                if diversify and ply < 10:
                    play = play ** .75
                    play /= play.sum()
                    play *= .88
                    play[root.allowed] += .12 / len(root.allowed)
                i = rng.choice(len(play), p=play / play.sum())
            else:
                i = root.n.argmax()
            kind, outcome = root.results[i]
            if kind != "end" and ply + 1 < limit:
                remaining.append((rules.swap_colours(outcome), history, varied))
                continue
            winner = (ply % 2) ^ outcome if kind == "end" else 2
            stats[winner] += 1
            if report is not None:
                group = "varied" if varied else "standard"
                report[group][winner] += 1
                report[group + "_length"] += len(history)
            for t, state in enumerate(history):
                z = 0 if winner == 2 else (1 if t % 2 == winner else -1)
                samples.append((*state, z))
        active = remaining
        del roots
        if not active:
            break
    return samples, stats

