"""Eight-player all-play-all tournaments over immutable fleet snapshots."""
import argparse
from itertools import combinations
import json
import os
from pathlib import Path
import socket
import time

STAGES = (2200, *range(4000, 32001, 4000))
PAIRS = 32
SIMS = 96
MATCHES = 28


def entrants(stage, previous=None):
    if stage == STAGES[0]:
        return [1000, 1300, 1600, 1800, 1900, 2000, 2100, 2200]
    stride = 500 if stage == 4000 else 1000
    return [s["step"] for s in previous["standings"][:4]] + [
        stage - stride * i for i in (3, 2, 1, 0)]


def score(stage, players, matches):
    if len(players) != 8 or len(set(players)) != 8:
        raise ValueError("Expected eight distinct entrants")
    expected = set(combinations(players, 2))
    table = {n: dict(step=n, wins=0, draws=0, losses=0, points=0, direct=0) for n in players}
    for a, b, w, d, l in matches:
        if (a, b) not in expected or min(w, d, l) < 0 or w+d+l != 2 * PAIRS:
            raise ValueError("Invalid or duplicate fixture")
        expected.remove((a, b))
        for n, wins, losses in ((a, w, l), (b, l, w)):
            row = table[n]
            row["wins"] += wins
            row["draws"] += d
            row["losses"] += losses
            row["points"] += wins + .5 * d
    if expected:
        raise ValueError("Incomplete tournament")
    for a, b, w, d, l in matches:
        if table[a]["points"] == table[b]["points"]:
            table[a]["direct"] += w + .5 * d
            table[b]["direct"] += l + .5 * d
    standings = sorted(table.values(), key=lambda s:
                       (-s["points"], -s["direct"], -s["wins"], s["step"]))
    return dict(stage=stage, players=players, seed=927001+stage, simulations=SIMS,
                pairs=PAIRS, games=2 * PAIRS * MATCHES, standings=standings, matches=matches)


def publish_once(path, data):
    # A backup worker can take over a missing fixture without replacing a result.
    tmp = path.with_suffix(f".{socket.gethostname()}.{os.getpid()}.{time.time_ns()}.tmp")
    with tmp.open("x", encoding="utf-8") as f:
        f.write(json.dumps(data) + "\n")
    try:
        os.link(tmp, path)
    except FileExistsError:
        pass
    finally:
        tmp.unlink()


def play(root, stage, a, b):
    from siam.evaluation import arena
    import torch
    torch.set_num_threads(1)
    if (arena.PAIRS, arena.SIMS) != (PAIRS, SIMS):
        raise ValueError("Unexpected match format")
    def net(n):
        model, step = arena.decode((root / "opponents" / f"step-{n}.pt").read_bytes())
        if step != n:
            raise ValueError("Snapshot identifier mismatch")
        return model
    winners = arena.duel_games(net(b), net(a), seed=927001+stage)
    return [a, b, *arena.tally(winners)], winners


def record_sides(root, stage, index, result, winners):
    folder = root / "sides"
    folder.mkdir(exist_ok=True)
    path = folder / f"{stage:05}-{index:02}.json"
    publish_once(path, dict(match=result, winners=winners))


def replay(root, stage, rank):
    """Recover the side breakdown of a completed fixture from its snapshots."""
    report = json.loads((root / "cups" / f"results-{stage:05}.json").read_text())
    if report != score(stage, report["players"], report["matches"]):
        raise ValueError("Inconsistent tournament standings")
    expected = report["matches"][rank]
    result, winners = play(root, stage, *expected[:2])
    if result != expected:
        raise ValueError(f"Different replay result {result}, expected {expected}")
    record_sides(root, stage, rank, result, winners)
    print(result, "first", winners.count(0), "second", winners.count(1), flush=True)


def run(root, rank):
    if not 0 <= rank < MATCHES:
        raise ValueError("Rank must be 0..27")
    cups = root / "cups"
    cups.mkdir(exist_ok=True)
    previous = None
    for stage in STAGES:
        target = cups / f"results-{stage:05}.json"
        players = entrants(stage, previous)
        fixtures = list(combinations(players, 2))
        files = [cups / f"{stage:05}-{i:02}.json" for i in range(MATCHES)]
        start = None
        while not target.exists():
            if not (root / "opponents" / f"step-{stage}.pt").exists():
                if (root / "finished").exists():
                    return
                time.sleep(20)
                continue
            if start is None:
                start = time.monotonic()
            missing = [i for i, p in enumerate(files) if not p.exists()]
            if not missing:
                results = [json.loads(p.read_text()) for p in files]
                report = score(stage, players, results)
                publish_once(target, report)
                break
            # At five minutes and every two minutes after that the neighbour
            # of a missing worker retries its fixture.
            elapsed = time.monotonic() - start
            offset = 0 if elapsed < 300 else 1 + int((elapsed-300)//120)
            index = (rank + offset) % MATCHES
            if index not in missing:
                time.sleep(8)
                continue
            try:
                result, winners = play(root, stage, *fixtures[index])
                record_sides(root, stage, index, result, winners)
                publish_once(files[index], result)
                print(stage, index, result, flush=True)
            except OSError as exc:
                print("Shared storage retry", exc, flush=True)
                time.sleep(10)
        previous = json.loads(target.read_text())
        print("winner", stage, previous["standings"][0], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("rank", type=int)
    p.add_argument("--replay", type=int, choices=STAGES)
    args = p.parse_args()
    if args.replay is not None:
        replay(args.root, args.replay, args.rank)
    else:
        run(args.root, args.rank)
