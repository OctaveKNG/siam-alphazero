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
import threading

import numpy as np
import torch

from siam.engine.az import GEO, Net, search
from siam.engine import rules
from siam.checkpoints.sync import safe_path
from siam.paths import MODELS

STORE = MODELS / "arena"
PAIRS = 32
SIMS = 96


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


def openings(seed=20261227):
    rng = np.random.default_rng(seed)
    first = rules.moves(rules.initial_board(), 0, 5, GEO)
    for i in rng.choice(len(first), PAIRS, replace=False):
        board = first[i][1][1]
        seconds = rules.moves(board, 1, 5, GEO)
        yield seconds[int(rng.integers(len(seconds)))][1][1]


def duel_games(champion, challenger, seed=20261227):
    """Winners by opening, challenger as first then second. None denotes the cap."""
    rng = np.random.default_rng(0)
    active = [(board, 2 * i + side) for i, board in enumerate(openings(seed)) for side in (0, 1)]
    winners = [None] * len(active)
    for ply in range(2, 200):
        remaining = []
        for side in (0, 1):
            boards = [b for b, game in active if game % 2 == side]
            games = [game for _, game in active if game % 2 == side]
            if not boards:
                continue
            turn = side == ply % 2
            net = challenger if turn else champion
            roots = search(net, boards, "cpu", SIMS, rng, noise=False)
            if len(roots) != len(games):
                raise RuntimeError("Search returned an incomplete batch")
            for game, root in zip(games, roots):
                kind, result = root.results[root.n.argmax()]
                if kind != "end":
                    remaining.append((rules.swap_colours(result), game))
                else:
                    # Each search uses the side to move as colour zero. A push
                    # can win for the opponent, so the last mover isn't enough.
                    winners[game] = (ply % 2) ^ int(result)
        active = remaining
        if not active:
            break
    return winners


def tally(winners):
    """Wins, draws and losses for the challenger in paired games."""
    wins = sum(winner == i % 2 for i, winner in enumerate(winners))
    draws = winners.count(None)
    return wins, draws, len(winners) - wins - draws


def duel(champion, challenger, seed=20261227):
    return tally(duel_games(champion, challenger, seed))


def promoted(w, d, l):
    return w + .5 * d >= .55 * (w + d + l)


def history():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(STORE.glob("result-*.json"))]


def leaderboard(rows):
    """Fit regularized Bradley-Terry strengths to all recorded head-to-head scores."""
    scores = {r["key"]: dict(iteration=r["iteration"], elo=r["elo"]) for r in rows}
    keys = list(scores)
    index = {k: i for i, k in enumerate(keys)}
    matches = [r for r in rows if "wins" in r]
    if not matches:
        for r in rows:
            if "against" in r:
                scores[r["against"]]["elo"] = r["opponent_elo"]
        return scores
    # Unit Gaussian prior in log-odds space keeps perfect results finite.
    x = np.zeros(len(keys))
    for _ in range(25):
        grad = x.copy()
        hessian = np.eye(len(x))
        for r in matches:
            i, j = index[r["key"]], index[r["against"]]
            total = r["wins"] + r["draws"] + r["losses"]
            p = 1 / (1 + np.exp(x[j] - x[i]))
            error = total * p - r["wins"] - .5 * r["draws"]
            grad[i] += error
            grad[j] -= error
            curvature = total * p * (1 - p)
            hessian[i, i] += curvature
            hessian[j, j] += curvature
            hessian[i, j] -= curvature
            hessian[j, i] -= curvature
        delta = np.linalg.solve(hessian, grad)
        x -= delta
        if np.max(np.abs(delta)) < 1e-8:
            break
    for i, key in enumerate(keys):
        scores[key]["elo"] = round(1500 + 400 * float(x[i]) / np.log(10))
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
        seed = 120000 + len(rows)
        w, d, l = duel(model(best), net, seed)
        promote = promoted(w, d, l)
        event.update(against=best, wins=w, draws=d, losses=l, sims=SIMS, seed=seed, engine="solver-v3",
                     champion=key if promote else best)
        fit = leaderboard(rows + [event])
        event.update(elo=fit[key]["elo"], opponent_elo=fit[best]["elo"])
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


def tournaments():
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((STORE / "cups").glob("results-*.json"))]


def sync_cups(source):
    from siam.evaluation.tournament import score
    remote = safe_path(source)
    if not remote.endswith(".pt") or remote.startswith("-"):
        raise ValueError("Invalid source")
    directory = (Path(remote).parent / "cups").as_posix()
    command = f"for f in {directory}/results-*.json; do if test -f \"$f\"; then cat \"$f\"; fi; done"
    output = subprocess.check_output(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                                      source.split(":")[0], command], timeout=30)
    destination = STORE / "cups"
    destination.mkdir(parents=True, exist_ok=True)
    for line in output.splitlines():
        report = json.loads(line)
        stage = int(report["stage"])
        if report != score(stage, report["players"], report["matches"]):
            raise ValueError("Inconsistent tournament standings")
        path = destination / f"results-{stage:05}.json"
        if not path.exists():
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(line + b"\n")
            tmp.replace(path)
            print("Tournament imported", stage, flush=True)


def watch_cups(source):
    while True:
        try:
            sync_cups(source)
        except Exception as exc:
            print("Tournament sync failed, retrying:", repr(exc), flush=True)
        time.sleep(120)


def run(source, interval, cups=False):
    STORE.mkdir(exist_ok=True, parents=True)
    for path in sorted(STORE.parent.glob("siam-*.pt")):
        evaluate(path.read_bytes())
    if cups and source:
        threading.Thread(target=watch_cups, args=(source,), daemon=True).start()
    previous = None
    while source:
        try:
            remote = safe_path(source)
            if not remote.endswith(".pt") or remote.startswith("-"):
                raise ValueError("Invalid checkpoint")
            if cups:
                tested = {r["iteration"] for r in history()}
                for report in reversed(tournaments()):
                    leader = report["standings"][0]["step"]
                    if leader not in tested:
                        path = Path(remote).parent / "opponents" / f"step-{leader}.pt"
                        evaluate(fetch(source.split(":")[0] + ":" + path.as_posix()))
                        break
            signature = subprocess.check_output(
                ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                 source.split(":")[0], "stat", "-c", "%i:%Y:%s", remote], timeout=20)
            if signature != previous:
                evaluate(fetch(source))
                previous = signature
        except Exception as exc:
            print("Sync/evaluation failed, retrying:", repr(exc), flush=True)
        time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source")
    parser.add_argument("--cups", action="store_true")
    parser.add_argument("--interval", type=int, default=120)
    args = parser.parse_args()
    torch.set_num_threads(1)
    run(args.source, max(30, args.interval), args.cups)
