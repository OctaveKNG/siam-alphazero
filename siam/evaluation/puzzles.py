"""Sample legal Siam tactics, independently of any evaluated policy."""
import argparse
import ctypes
from functools import lru_cache
import json
from pathlib import Path
import random
import sys

import numpy as np

from siam.engine import rules
from siam.training.symmetry import CELL, SOURCE

GEO = rules.Geometry()
DEPTHS = (1, 3, 5, 7)


@lru_cache(maxsize=1)
def oracle():
    suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
    path = Path(__file__).with_name("siam_force" + suffix)
    if not path.is_file():
        raise RuntimeError("Build the benchmark library as described in docs/evaluation.md")
    fn = ctypes.CDLL(str(path)).siam_force
    fn.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    fn.restype = None
    return fn


def forced(boards, attacker, plies):
    """Odd plies start with the attacker, even plies with the defender."""
    if attacker not in (0, 1) or not 1 <= plies <= 7:
        raise ValueError("Invalid tactical query")
    raw = b"".join(bytes(b) for b in boards)
    if len(raw) != 25 * len(boards) or any(c > 9 for c in raw):
        raise ValueError("Expected 5x5 boards")
    out = np.empty(len(boards), dtype=np.uint8)
    oracle()(raw, len(boards), attacker, plies, out.ctypes.data)
    return out.astype(bool)


def distance(board, player, limit):
    return next((d for d in DEPTHS if d <= limit and forced([board], player, d)[0]), None)


def solutions(board, kind, depth):
    """Check all legal first moves against every possible continuation."""
    moves = rules.moves(board, 0, 5, GEO)
    attack = kind == "attack"
    if kind not in ("attack", "defence") or depth not in DEPTHS:
        raise ValueError("Invalid puzzle")
    live = [b for _, (tag, b) in moves if tag != "end"]
    if attack:
        ok = forced(live, 0, depth - 1) if depth > 1 else np.zeros(len(live), dtype=bool)
    else:
        ok = ~forced(live, 1, depth)
        # Require a genuine trap at this depth, not just immediate blunders.
        if depth > 1 and not np.any(~ok & ~forced(live, 1, depth - 2)):
            return []
    choices = iter(ok)
    return [name for name, (tag, b) in moves if (b == 0 if tag == "end" else next(choices))]


def make_case(board, kind, depth):
    attacker = int(kind == "defence")
    if distance(board, attacker, depth) != depth:
        return None
    if attacker and distance(board, 0, depth):
        return None
    accepted = solutions(board, kind, depth)
    total = len(rules.moves(board, 0, 5, GEO))
    if not accepted or len(accepted) * 2 > total:
        return None
    return dict(kind=kind, depth=depth, board=rules.to_str(board), legal=total, answers=accepted)


def canonical(board):
    """Collapse all rotations and reflections after normalizing the side to move."""
    return min(bytes(row) for row in CELL[np.arange(8)[:, None], np.asarray(board)[SOURCE]].astype('u1'))


def candidates(rng):
    # Legal random games, biased towards pushes to reach tactical positions.
    while True:
        board = rules.initial_board()
        history = []
        positions = []
        for _ in range(48):
            moves = [(m, b) for m, (k, b) in rules.moves(board, 0, 5, GEO) if k != "end"]
            if not moves:
                break
            pushes = [pair for pair in moves if "push" in pair[0]]
            label, after = rng.choice(pushes if pushes and rng.random() < .55 else moves)
            board = rules.swap_colours(after)
            history.append(label)
            if any(c == rules.ROCK and GEO.border[s] for s, c in enumerate(board)):
                positions.append((board, history.copy()))
        rng.shuffle(positions)
        yield positions


def generate(seed, count, limit):
    rng = random.Random(seed)
    if count < 1 or limit not in DEPTHS:
        raise ValueError("Invalid sample size or depth")
    pending = {(kind, d, side): (count + 1 - side) // 2
               for d in DEPTHS if d <= limit for kind in ("attack", "defence")
               for side in range(min(2, count))}
    seen = set()
    for positions in candidates(rng):
        # Keep at most one puzzle per trajectory and balance both sides.
        for board, history in positions:
            side = len(history) % 2
            key = canonical(board)
            if key in seen:
                continue
            for kind, depth, turn in sorted(pending, key=lambda x: x[1]):
                if turn != side:
                    continue
                case = make_case(board, kind, depth)
                if case:
                    seen.add(key)
                    yield dict(case, moves=history)
                    pending[kind, depth, turn] -= 1
                    if not pending[kind, depth, turn]:
                        del pending[kind, depth, turn]
                    if not pending:
                        return
                    break
            else:
                continue
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=9811)
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--depth", type=int, choices=DEPTHS, default=7)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("Expected a positive sample size")
    for item in generate(args.seed, args.count, args.depth):
        print(json.dumps(item, separators=(",", ":")), flush=True)
