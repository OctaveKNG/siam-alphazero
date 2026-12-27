"""Paired games from the normal start at the web interface's search budget."""
import argparse
import json
from pathlib import Path

import torch

from siam.evaluation.arena import decode
from siam.engine.game import respond


def game(first, second, simulations=512):
    moves = []
    for ply in range(200):
        net, step = (first, second)[ply % 2]
        state = respond(dict(moves=moves, bot=simulations), net, step)
        moves = state["moves"]
        if state["winner"] is not None:
            break
    return dict(first=first[1], second=second[1], simulations=simulations,
                winner=state["winner"], moves=moves)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("a", type=Path)
    p.add_argument("b", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    a, b = [decode(path.read_bytes()) for path in (args.a, args.b)]
    for first, second in [(a, b), (b, a)]:
        print(json.dumps(game(first, second)), flush=True)
