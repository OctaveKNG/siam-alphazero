"""D4 permutations for the 5x5 board, oriented animals and 33 action planes."""
import numpy as np


def permutations(k):
    # Reflect east/west first, then rotate clockwise. North increases y.
    turn = k % 4
    directions = ((-1 if k >= 4 else 1) * np.arange(4) + turn) % 4
    squares = []
    for s in range(25):
        x, y = s % 5, s // 5
        if k >= 4:
            x = 4 - x
        for _ in range(turn):
            x, y = y, 4 - x
        squares.append(x + 5 * y)
    cells = np.r_[0, 1, 2 + directions, 6 + directions]
    planes = [base + d for base in (0, 4, 8, 12) for d in directions]
    planes.append(16)
    planes.extend(17 + 4 * step + facing for step in directions for facing in directions)
    actions = (25 * np.array(planes)[:, None] + squares).ravel()
    return squares, cells, actions


SQUARE, CELL, ACTION = map(np.array, zip(*(permutations(k) for k in range(8))))
SOURCE = SQUARE.argsort(axis=1)
POLICY_SOURCE = ACTION.argsort(axis=1)


def augment(boards, policy, symmetries):
    """Sampled independently at replay time. Keep illegal markers and values intact."""
    k = np.asarray(symmetries)
    oriented = CELL[k[:, None], np.take_along_axis(boards, SOURCE[k], axis=1)]
    targets = np.take_along_axis(policy, POLICY_SOURCE[k], axis=1)
    return oriented.astype(boards.dtype), targets
