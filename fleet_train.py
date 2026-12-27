"""Asynchronous training on trusted machines with a private shared filesystem."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import socket
import time

import numpy as np
import torch

from az import Net, selfplay
from train import batch, update, update_budget


def publish(data, path):
    tmp = path.with_suffix(".partial")
    torch.save(data, tmp)
    tmp.replace(path)


def load(path):
    # A different host may have replaced the inode between stat and read.
    for _ in range(60):
        try:
            return torch.load(io.BytesIO(path.read_bytes()), weights_only=True, map_location="cpu")
        except (OSError, EOFError, RuntimeError):
            time.sleep(.5)
    raise TimeoutError(path)


def actor(root, latest, index):
    host = socket.gethostname().split(".")[0]
    slot = root / f"{host}-{index}.batch"
    ack = slot.with_suffix(".ack")
    seq = load(slot)["seq"] if slot.exists() else 0
    rng = np.random.default_rng([9021, index, seq, *host.encode()])
    net = Net()
    while not (root / "finished").exists():
        try:
            if time.time() - latest.stat().st_mtime > 900:
                return
            if seq and int(ack.read_text()) < seq:
                time.sleep(1)
                continue
        except (OSError, ValueError):
            time.sleep(1)
            continue
        state = load(latest)
        net.load_state_dict(state["model"])
        report = {}
        samples, stats = selfplay(net, "cpu", 8, 96, 200, rng, report=report)
        boards, ids, probs, z = zip(*samples)
        seq += 1
        data = dict(seq=seq, step=state["iteration"], stats=stats, report=report,
                    boards=torch.tensor(boards, dtype=torch.uint8),
                    lengths=torch.tensor(list(map(len, ids))),
                    ids=torch.from_numpy(np.concatenate(ids)),
                    probs=torch.from_numpy(np.concatenate(probs)),
                    values=torch.tensor(z))
        publish(data, slot)
        print(seq, data["step"], len(z), report, flush=True)


def ingest(memory, d):
    offset = 0
    ids, probs = d["ids"].numpy(), d["probs"].numpy()
    for b, n, z in zip(d["boards"].numpy(), d["lengths"].tolist(), d["values"].tolist()):
        memory.append((b, ids[offset:offset+n], probs[offset:offset+n], z))
        offset += n
    del memory[:-100000]


def learn(root, latest, resume, target):
    state = load(resume)
    net = Net()
    net.load_state_dict(state["model"])
    opt = torch.optim.AdamW(net.parameters(), lr=.001)
    opt.load_state_dict(state["optimizer"])
    for group in opt.param_groups:
        group["lr"] = .0005
    step = state["iteration"]
    state["config"].update(augmentation="D4", lr=.0005, selfplay="mixed-v2", iterations=target)
    rng = np.random.default_rng([9021, step])
    print("resume", step, "target", target, flush=True)
    if not latest.exists():
        publish(state, latest)
    memory, stamps, workers = [], {}, set()
    games = positions = pending = fresh = 0
    stats = Counter()
    start = last = time.monotonic()
    while step < target:
        paths = sorted(root.glob("*.batch"))
        rng.shuffle(paths)
        for path in paths:
            try:
                stamp = path.stat().st_mtime_ns
                if stamps.get(path) == stamp:
                    continue
                d = load(path)
                ack = path.with_suffix(".ack")
                if ack.exists() and int(ack.read_text()) >= d["seq"]:
                    stamps[path] = stamp
                    continue
            except OSError:
                continue
            stamps[path] = stamp
            receipt = path.with_suffix(".receipt")
            receipt.write_text(str(d["seq"]))
            receipt.replace(ack)
            lag = step - d["step"]
            if not 0 <= lag <= 32:
                print("skipped", path.stem, "lag", lag, flush=True)
                continue
            workers.add(path.stem)
            ingest(memory, d)
            n = len(d["boards"])
            fresh += n
            positions += n
            games += sum(d["stats"])
            pending += sum(d["stats"])
            for group in ("standard", "varied"):
                stats[group + "_plies"] += d["report"][group + "_length"]
                for label, count in zip(("first", "second", "cap"), d["report"][group]):
                    stats[group + "_" + label] += count
            if pending < 32 or len(memory) < 1024:
                continue
            updates = update_budget(fresh, 128, 32)
            losses = [update(net, opt, batch(memory, 128, rng, "cpu")) for _ in range(updates)]
            pi, v = torch.stack(losses).mean(0).tolist()
            step += 1
            state.update(iteration=step, model=net.state_dict(), optimizer=opt.state_dict())
            publish(state, latest)
            last = time.monotonic()
            print(json.dumps(dict(step=step, actors=len(workers), games=games,
                                  positions=positions, seconds=round(last-start, 2),
                                  fresh=fresh, updates=updates, pi=pi, value=v, **stats)), flush=True)
            pending = fresh = 0
            stats.clear()
            if step >= target:
                break
        if time.monotonic() - last > 900:
            raise TimeoutError("no update for 15 minutes")
        time.sleep(.2)
    (root / "finished").touch()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("role", help="learn or a unique nonnegative worker number per host")
    p.add_argument("--latest", type=Path, required=True)
    p.add_argument("--resume", type=Path)
    p.add_argument("--target", type=int, default=1000)
    args = p.parse_args()
    torch.set_num_threads(1)
    if args.role == "learn":
        if not args.resume:
            p.error("learner requires --resume")
        learn(args.root, args.latest, args.resume, args.target)
    else:
        actor(args.root, args.latest, int(args.role))
