"""Audit exported games for verifiable short tactics. No network or weights needed."""
import argparse
import json
from pathlib import Path
import sys

from siam.engine import rules
from siam.engine.az import GEO
from siam.engine.proof import NATIVE, grades


def analyse(record):
    board = rules.initial_board()
    moves = record["moves"]
    if not isinstance(moves, list) or not all(isinstance(m, str) for m in moves):
        raise ValueError("Invalid move list")
    mistakes = []
    winner = None
    depth = 6 if NATIVE else 4
    for ply, label in enumerate(moves, 1):
        if winner is not None:
            raise ValueError("Moves after terminal position")
        legal = dict(rules.moves(board, 0, 5, GEO))
        if label not in legal:
            raise ValueError(f"Illegal move at ply {ply}: {label}")
        scores = dict(zip(legal, map(int, grades(list(legal.values()), depth))))
        played = scores[label]
        wins = {m: d for m, d in scores.items() if d > 0}
        alternatives = []
        if wins and played <= 0:
            best = min(wins.values())
            reason = "gain force disponible"
            alternatives = [m for m, d in wins.items() if d == best]
        elif not wins and played < 0:
            reason = "defaite forcee evitable a cet horizon"
            alternatives = [m for m, d in scores.items() if d == 0]
        if alternatives:
            side = (ply - 1) % 2
            mistakes.append(dict(ply=ply, side=side, move=label, proof=played,
                                 reason=reason, alternatives=alternatives))
        kind, result = legal[label]
        if kind == "end":
            winner = (ply - 1) % 2 ^ result
        else:
            board = rules.swap_colours(result)
    return dict(iteration=record.get("iteration"), human=record.get("human"),
                horizon=depth, mistakes=mistakes, winner=winner)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, nargs="?", help="JSON file or standard input")
    args = parser.parse_args()
    text = args.game.read_text(encoding="utf-8-sig") if args.game else sys.stdin.read()
    print(json.dumps(analyse(json.loads(text)), indent=2))
