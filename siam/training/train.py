"""Synchronous self-play and distributed learning. One replay buffer per rank."""
import argparse
import os
from pathlib import Path
import time

import numpy as np
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel

from siam.training.symmetry import augment
from siam.engine.az import ACTIONS, Net, selfplay


def batch(memory, size, rng, device, tactics=None):
    boards = np.empty((size, 25), np.uint8)
    policy = np.full((size, ACTIONS), -1, np.float32)
    values = np.empty(size, np.float32)
    special = min(size // 6, len(tactics)) if tactics else 0
    picks = [memory[i] for i in rng.integers(len(memory), size=size-special)]
    if special:
        picks.extend(tactics[i] for i in rng.choice(len(tactics), size=special, replace=False))
    for i, (board, ids, probs, z) in enumerate(picks):
        boards[i], values[i] = board, z
        policy[i, ids] = probs
    boards, policy = augment(boards, policy, rng.integers(8, size=size))
    return [torch.as_tensor(a, device=device) for a in (boards, policy, values)]


def update_budget(fresh, batch_size, maximum):
    # Limit reuse when games get short, even with a large replay buffer.
    return max(1, min(maximum, 2 * fresh // batch_size))


def update(model, opt, data):
    boards, policy, values = data
    logits, pred = model(boards)
    logp = logits.masked_fill(policy < 0, -1e9).log_softmax(1)
    pi = -(policy.clamp_min(0) * logp).sum(1).mean()
    v = (pred - values).square().mean()
    opt.zero_grad(set_to_none=True)
    (pi + v).backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
    opt.step()
    return torch.stack([pi.detach(), v.detach()])


def train(a):
    rank = int(os.getenv("RANK", 0))
    world = int(os.getenv("WORLD_SIZE", 1))
    cuda = torch.cuda.is_available() and not a.cpu
    device = torch.device("cuda", int(os.getenv("LOCAL_RANK", 0))) if cuda else torch.device("cpu")
    if cuda:
        torch.cuda.set_device(device)
        torch.set_float32_matmul_precision("high")
    torch.set_num_threads(1)
    if world > 1 and not dist.is_initialized():
        dist.init_process_group("nccl" if cuda and dist.is_nccl_available() else "gloo")
    torch.manual_seed(a.seed)
    net = Net(a.width, a.blocks).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    start = 0
    if a.resume:
        state = torch.load(a.resume, map_location="cpu", weights_only=True)
        net.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        start = state["iteration"]
    model = DistributedDataParallel(net, device_ids=[device.index] if cuda else None) if world > 1 else net
    memory = []
    out = Path(a.out)
    if rank == 0:
        out.mkdir(exist_ok=True, parents=True)
        print(f"device={device} ranks={world} start={start}", flush=True)
    for step in range(start + 1, a.iterations + 1):
        begin = time.monotonic()
        rng = np.random.default_rng([a.seed, rank, step])
        samples, stats = selfplay(net, device, a.games, a.sims, a.limit, rng, a.explore)
        memory.extend(samples)
        del memory[:-a.capacity]
        model.train()
        losses = torch.zeros(2, device=device)
        fresh = len(samples)
        if world > 1:
            count = torch.tensor(fresh, device=device)
            dist.all_reduce(count)
            fresh = int(count.item()) // world
        updates = update_budget(fresh, a.batch, a.updates)
        for _ in range(updates):
            losses += update(model, opt, batch(memory, a.batch, rng, device))
        metrics = torch.cat((losses / (updates * world),
                             torch.tensor(stats + [len(samples)], device=device)))
        if world > 1:
            dist.all_reduce(metrics)
        if rank == 0:
            pi, v, e, r, draws, n = metrics.tolist()
            print(f"{step} pi={pi:.4f} v={v:.4f} E/R/cap={e:g}/{r:g}/{draws:g} "
                  f"positions={n:g} updates={updates} seconds={time.monotonic()-begin:.2f}", flush=True)
            state = dict(iteration=step, model=net.state_dict(),
                         optimizer=opt.state_dict(), config=vars(a))
            tmp = out / "latest.tmp"
            torch.save(state, tmp)
            tmp.replace(out / "latest.pt")


def args():
    p = argparse.ArgumentParser()
    for name, default in dict(iterations=1000, games=32, sims=96, limit=200, explore=20,
                              capacity=100000, updates=32, batch=128, width=64,
                              blocks=5, seed=42).items():
        p.add_argument("--" + name, type=int, default=default)
    p.add_argument("--lr", type=float, default=.001)
    p.add_argument("--out", default="runs/default")
    p.add_argument("--resume")
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    if any(v < (0 if k in ("seed", "explore") else 1)
           for k, v in vars(a).items() if type(v) is int) or a.width % 8 or a.lr <= 0:
        p.error("positive parameters required (seed/explore may be zero), width multiple of 8")
    return a


def main():
    try:
        train(args())
    finally:
        if dist.is_initialized():
            dist.destroy_process_group()



if __name__ == "__main__":
    main()
