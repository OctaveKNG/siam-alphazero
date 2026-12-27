"""Bounded game-theoretic proofs for Siam(5,5). Positive is good for the mover."""
import ctypes
from functools import lru_cache
import os
from pathlib import Path
import sys

import numpy as np

from siam.engine import rules as r
from siam.engine.tactics import GEO, can_eject
from siam.paths import ROOT


def _native():
    suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
    path = Path(__file__).with_name("siam_proof" + suffix)
    if not path.is_file():
        path = ROOT / path.name  # Existing builds from the flat layout.
    if os.getenv("SIAM_PYTHON_ONLY") or not path.is_file():
        return None
    fn = ctypes.CDLL(str(path)).siam_proofs_v1
    fn.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    fn.restype = None
    return fn


NATIVE = _native()


@lru_cache(32768)
def forced(board, turn, attacker, plies):
    """Reference oracle with bounded recursion. Horizon exhaustion proves nothing."""
    if plies == 1:
        return can_eject(board, attacker)
    if turn != attacker and plies == 2 and not any(
            c == r.ROCK and GEO.border[s] for s, c in enumerate(board)):
        return False
    answers = (x == attacker if kind == "end" else forced(x, 1-turn, attacker, plies-1)
               for _, (kind, x) in r.moves(board, turn, 5, GEO))
    return any(answers) if turn == attacker else all(answers)


def reference(board, depth):
    for distance in range(2, depth + 1):
        if forced(board, 1, (distance + 1) % 2, distance - 1):
            return distance if distance % 2 else -distance
    return 0


def grades(results, depth):
    """Grade each legal edge. The distance is a certified bound, not a heuristic."""
    if not 1 <= depth <= 6:
        raise ValueError("Expected a depth from 1 through 6")
    scores = np.zeros(len(results), dtype=np.int16)
    indices, boards = [], []
    for i, (kind, b) in enumerate(results):
        if kind == 'end':
            scores[i] = 1 if b == 0 else -1
        elif depth > 1:
            indices.append(i)
            boards.append(b)
    if boards:
        if NATIVE:
            buf = b"".join(bytes(b) for b in boards)
            if len(buf) != len(boards) * 25:
                raise ValueError("Invalid 5x5 position")
            out = np.empty(len(boards), dtype=np.int8)
            NATIVE(buf, len(boards), min(depth, 5), out.ctypes.data)
            scores[indices] = out
            if depth == 6:
                # The opponent moves first after our candidate. One extra
                # expansion exposes every forced win in their next five plies.
                for i, board in zip(indices, boards):
                    if scores[i] == 0 and opponent_wins_five(board):
                        scores[i] = -6
        else:
            scores[indices] = [reference(b, depth) for b in boards]
    return scores


@lru_cache(8192)
def opponent_wins_five(board):
    replies = r.moves(r.swap_colours(board), 0, 5, GEO)
    return bool((grades([outcome for _, outcome in replies], 5) > 0).any())
