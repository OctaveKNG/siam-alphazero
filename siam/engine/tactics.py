"""Immediate ejections on the standard board, including pushes from reserve."""
from functools import lru_cache

from siam.engine.rules import Geometry, ROCK, animal

GEO = Geometry()


def rays():
    for edge in range(25):
        for d in range(4):
            if GEO.step[edge][d] is None:
                s = edge
                line = []
                for _ in range(4):
                    s = GEO.step[s][(d + 2) % 4]
                    line.append(s)
                yield edge, d, tuple(line)


RAYS = tuple(rays())


@lru_cache(32768)
def can_eject(board, player):
    # Scan from the ejected rock back towards possible pushers. The first
    # aligned animal fixes ownership, even if a different animal starts the push.
    for edge, d, line in RAYS:
        if board[edge] != ROCK:
            continue
        force, rocks, aligned = 0, 1, False
        for s in line:
            c = board[s]
            if not c:
                break
            if c == ROCK:
                rocks += 1
            elif (c - 2) % 4 == d:
                if not aligned and c != animal(player, d):
                    break
                aligned = True
                force += 1
                if c == animal(player, d) and force >= rocks:
                    return True
            elif (c - 2) % 4 == (d + 2) % 4:
                force -= 1
        else:
            if force + 1 >= rocks and sum(board.count(animal(player, o)) for o in range(4)) < 5:
                return True
    return False


def candidates(results):
    wins = [i for i, outcome in enumerate(results) if outcome == ("end", 0)]
    if wins:
        return wins
    ongoing = [i for i, (kind, _) in enumerate(results) if kind == "board"]
    safe = [i for i in ongoing if not can_eject(results[i][1], 1)]
    return safe or ongoing or list(range(len(results)))
