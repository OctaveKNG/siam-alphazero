"""Evaluate challenger snapshots with paired openings and persist local results."""
import argparse
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import subprocess
import time

import numpy as np
import torch

from az import GEO, Net, search
import siam_rules as rules
from sync_model import safe_path

BASE = Path(__file__).resolve().parent
STORE = BASE / "models" / "arena"
PAIRS = 16
SIMS = 32


def decode(raw):
    state = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
    cfg = state["config"]
    net = Net(cfg["width"], cfg["blocks"])
    net.load_state_dict(state["model"])
    if not all(torch.isfinite(p).all() for p in net.parameters()):
        raise ValueError("Non-finite model")
    return net.eval(), int(state["iteration"])


@lru_cache(maxsize=4)
def model(key):
    return decode((STORE / (key + ".pt")).read_bytes())[0]


def openings():
    rng = np.random.default_rng(20261227)
    first = rules.moves(rules.initial_board(), 0, 5, GEO)
    for i in rng.choice(len(first), PAIRS, replace=False):
        board = first[i][1][1]
        seconds = rules.moves(board, 1, 5, GEO)
        yield seconds[int(rng.integers(len(seconds)))][1][1]


def duel(champion, challenger):
    """Both networks play each opening with both colours. Results for challenger."""
    rng = np.random.default_rng(0)
    active = [(board, side) for board in openings() for side in (0, 1)]
    wins = losses = 0
    for ply in range(2, 200):
        remaining = []
        for side in (0, 1):
            boards = [b for b, colour in active if colour == side]
            if not boards:
                continue
            turn = side == ply % 2
            net = challenger if turn else champion
            roots = search(net, boards, "cpu", SIMS, rng, noise=False)
            for root in roots:
                kind, result = root.results[root.n.argmax()]
                if kind != "end":
                    remaining.append((rules.swap_colours(result), side))
                elif (result == 0) == turn:
                    wins += 1
                else:
                    losses += 1
        active = remaining
        if not active:
            break
    return wins, 2 * PAIRS - wins - losses, losses


def decision(w, d, l, rating):
    # Batch Elo. Each unseen candidate starts at 1500. K=12 per game.
    points = w + .5 * d
    expected = (w + d + l) / (1 + 10 ** ((rating - 1500) / 400))
    delta = round(12 * (points - expected))
    return points >= .55 * (w + d + l), 1500 + delta, rating - delta


def history():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(STORE.glob("result-*.json"))]


def leaderboard(rows):
    scores = {}
    for row in rows:
        scores[row["key"]] = dict(iteration=row["iteration"], elo=row["elo"])
        if row.get("against"):
            scores[row["against"]]["elo"] = row["opponent_elo"]
    return scores


def evaluate(raw):
    key = hashlib.sha256(raw).hexdigest()
    rows = history()
    if any(row["key"] == key for row in rows):
        return
    net, step = decode(raw)
    path = STORE / (key + ".pt")
    if not path.exists():
        temp = STORE / (key + ".partial")
        temp.write_bytes(raw)
        temp.replace(path)
    event = dict(key=key, iteration=step, elo=1500, champion=key)
    if rows:
        best = rows[-1]["champion"]
        scores = leaderboard(rows)
        print("Duel", step, "vs", scores[best]["iteration"], flush=True)
        w, d, l = duel(model(best), net)
        promote, elo, other = decision(w, d, l, scores[best]["elo"])
        event.update(against=best, wins=w, draws=d, losses=l, sims=SIMS,
                     elo=elo, opponent_elo=other, champion=key if promote else best)
    event["date"] = datetime.now(timezone.utc).isoformat()
    dest = STORE / f"result-{len(rows):06}.json"
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(event), encoding="utf-8")
    tmp.replace(dest)
    print(event, flush=True)


def fetch(source):
    remote = safe_path(source)
    if not remote.endswith(".pt") or remote.startswith("-"):
        raise ValueError("Expected a checkpoint")
    return subprocess.check_output(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
         source.split(":")[0], "cat", remote], timeout=45)


def run(source, interval):
    STORE.mkdir(exist_ok=True, parents=True)
    for path in sorted(STORE.parent.glob("siam-*.pt")):
        evaluate(path.read_bytes())
    while source:
        try:
            evaluate(fetch(source))
        except Exception as exc:
            print("Sync/evaluation failed, retrying:", repr(exc), flush=True)
        time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source")
    parser.add_argument("--interval", type=int, default=120)
    args = parser.parse_args()
    torch.set_num_threads(1)
    run(args.source, max(30, args.interval))
