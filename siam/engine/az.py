"""Policy/value model and PUCT batched across independent games."""
from functools import lru_cache

import numpy as np
import torch
from torch import nn

from siam.engine import rules
from siam.engine.tactics import candidates
from siam.engine.proof import NATIVE, grades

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
    """Each edge has a visit estimate AND an independent signed proof distance."""
    def __init__(self, board, logits, value=0., depth=1):
        self.board = board
        moves = rules.moves(board, 0, 5, GEO)
        self.ids = np.array([action(m) for m, _ in moves], dtype=np.int16)
        self.results = [r for _, r in moves]
        scores = logits[self.ids].astype(np.float64)
        self.prior = np.exp(scores - scores.max())
        self.prior /= self.prior.sum()
        self.p = self.prior
        self.n = np.zeros(len(moves), dtype=np.int32)
        self.w = np.zeros(len(moves))
        self.children = {}
        self.total = 0
        self.value = float(value)
        self.edges = grades(self.results, depth)
        self.refresh()

    def refresh(self):
        wins = self.edges[self.edges > 0]
        if len(wins):
            self.proven = int(wins.min())
        elif np.all(self.edges < 0):
            self.proven = int(self.edges.min())  # delay forced loss
        else:
            self.proven = 0
        self.allowed = np.flatnonzero(self.edges == self.proven)

    def protect(self, depth=4):
        # Upgrade an interior node to a root without discarding deeper proofs.
        unknown = np.flatnonzero(self.edges == 0)
        if self.proven <= 0 and len(unknown):
            self.edges[unknown] = grades([self.results[i] for i in unknown], depth)
            self.refresh()
        self.p = np.zeros_like(self.prior)
        weights = self.prior[self.allowed] + 1e-8
        self.p[self.allowed] = weights / weights.sum()

    def select(self, c):
        ids = self.allowed
        if len(ids) == 1:
            return int(ids[0])
        # First-play urgency follows the current position. Starting every
        # unvisited edge at zero discouraged all exploration in winning lines.
        fpu = (self.w.sum() + self.value) / (self.total + 1) - .12
        q = np.where(self.n, self.w / np.maximum(1, self.n), max(-1., fpu))
        scores = q + c * np.sqrt(1 + self.total) * self.p / (1 + self.n)
        return int(ids[np.argmax(scores[ids])])

    def finish(self):
        # A late refutation voids even a formerly popular move.
        mask = self.edges == self.proven
        self.n[~mask] = 0
        self.w[~mask] = 0
        if self.proven:
            self.n[mask] = 1
            self.w[mask] = np.sign(self.proven)
        elif not self.n.any():
            self.n[self.select(1.5)] = 1
        self.total = int(self.n.sum())


@torch.inference_mode()
def evaluate(net, boards, device):
    x = torch.as_tensor(np.asarray(boards, dtype=np.uint8), device=device)
    logits, values = net(x)
    return logits.float().cpu().numpy(), values.float().cpu().numpy()


def backup(path, value, proof=0):
    """Propagate exact results only when certified. Never threshold the network."""
    for node, i in reversed(path):
        value = -value
        if proof:
            node.edges[i] = -proof - (1 if proof > 0 else -1)
            node.refresh()
        node.w[i] += value
        node.n[i] += 1
        node.total += 1
        proof = node.proven
        if proof:
            value = float(np.sign(proof))


def search(net, boards, device, simulations, rng, c=1.5, noise=True, reuse=None):
    if not boards or simulations < 1:
        raise ValueError("Non-empty search with positive budget required")
    # Cache only within this model call. Visit counts remain specific to a path.
    cache = {}

    def expand(batch, depth):
        missing = list(dict.fromkeys(b for b in batch if b not in cache))
        if missing:
            logits, values = evaluate(net, missing, device)
            cache.update(zip(missing, zip(logits, values)))
        return [Node(b, *cache[b], depth) for b in batch]

    roots = list(reuse) if reuse is not None else [None] * len(boards)
    fresh = [i for i, node in enumerate(roots) if node is None]
    for i, node in zip(fresh, expand([boards[i] for i in fresh], 1)):
        roots[i] = node
    for root, b in zip(roots, boards):
        if root.board != b:
            raise ValueError("Cannot reuse a tree for a different position")
        horizon = 6 if simulations >= 512 else 5 if simulations >= 128 else 4
        root.protect(horizon if NATIVE else 4)
        if noise and not root.proven:
            ids = root.allowed
            root.p[ids] = .65 * root.p[ids] + .25 * rng.dirichlet([.15] * len(ids)) + .10 / len(ids)

    for _ in range(simulations):
        leaves, paths = [], []
        for node in roots:
            if node.proven:
                continue
            path = []
            seen = set()
            while True:
                if node.proven:
                    backup(path, float(np.sign(node.proven)), node.proven)
                    break
                if node.board in seen:
                    # Neutral search cutoff only. A cycle does not prove a draw.
                    backup(path, 0.)
                    break
                seen.add(node.board)
                i = node.select(c)
                path.append((node, i))
                if i not in node.children:
                    leaves.append(rules.swap_colours(node.results[i][1]))
                    paths.append(path)
                    break
                node = node.children[i]
        if leaves:
            for path, child in zip(paths, expand(leaves, 2 if NATIVE else 1)):
                parent, i = path[-1]
                parent.children[i] = child
                if NATIVE and len(path) == 1 and not child.proven:
                    child.protect(3)
                value = float(np.sign(child.proven)) if child.proven else child.value
                backup(path, value, child.proven)
        elif all(root.proven for root in roots):
            break
    for root in roots:
        root.finish()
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
             diversify=True, report=None, opponent=None, opponent_side=1):
    net.eval()
    if opponent is not None:
        opponent.eval()
    prefixes = [0 if not diversify or i % 2 == 0 else int(rng.choice([2, 4, 6]))
                for i in range(games)]
    active = [(starting_board(rng, k), [], bool(k), None) for k in prefixes]
    if report is not None:
        report.update(tactical=[], standard=[0, 0, 0], varied=[0, 0, 0], standard_length=0, varied_length=0)
    samples, stats = [], [0, 0, 0]
    for ply in range(limit):
        other = opponent is not None and ply % 2 == opponent_side
        roots = search(opponent if other else net, [g[0] for g in active], device,
                       simulations, rng, reuse=[g[3] for g in active])
        remaining = []
        for (board, history, varied, _), root in zip(active, roots):
            policy = (root.n / root.total).astype(np.float32)
            tactical = root.proven == 3 or (not root.proven and len(root.allowed) <= 4)
            history.append((board, root.ids, policy, tactical, root.proven))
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
                subtree = root.children.get(i) if opponent is None else None
                remaining.append((rules.swap_colours(outcome), history, varied, subtree))
                continue
            winner = (ply % 2) ^ outcome if kind == "end" else 2
            stats[winner] += 1
            if report is not None:
                group = "varied" if varied else "standard"
                report[group][winner] += 1
                report[group + "_length"] += len(history)
            for t, (b, ids, pi, priority, proof) in enumerate(history):
                if opponent is not None and t % 2 == opponent_side:
                    continue
                z = 0 if winner == 2 else (1 if t % 2 == winner else -1)
                if proof:
                    z = 1 if proof > 0 else -1
                if report is not None and priority:
                    report["tactical"].append(len(samples))
                samples.append((b, ids, pi, z))
        active = remaining
        del roots
        if not active:
            break
    return samples, stats

