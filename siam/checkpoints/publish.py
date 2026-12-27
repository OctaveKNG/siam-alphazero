"""Prepare a Siam champion release. Network access requires explicit --publish."""
import argparse
import hashlib
import http.client
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

import torch

from siam.evaluation import arena

REPO = "OctaveKNG/siam-alphazero"


def selection(rows, cups, include_history=False):
    """Select by identity, not by the largest iteration number."""
    if not rows:
        raise ValueError("No arena results")
    entries = {r["key"]: r for r in rows}
    champion = rows[-1]["champion"]
    if entries[champion].get("engine") != "solver-v3":
        raise ValueError("Expected a solver-v3 champion")
    selected = {champion: ["Reigning champion"]}
    if include_history:
        eligible = {k: r for k, r in entries.items() if r.get("engine") == "solver-v3"}
        scores = arena.leaderboard(rows)
        best = max(eligible, key=lambda k: scores[k]["elo"])
        selected.setdefault(best, []).append(f'Highest Elo at release ({scores[best]["elo"]})')
        for c in reversed(cups):
            winner = c["standings"][0]
            keys = [k for k, r in eligible.items() if r["iteration"] == winner["step"]]
            if len(keys) != 1:
                raise ValueError(f'Expected one evaluated cup winner at step {winner["step"]}')
            key = keys[0]
            selected.setdefault(key, []).append(
                f'Tournament {c["stage"]} ({winner["points"]:g} pts)')
        for k, r in reversed(eligible.items()):
            if k == r["champion"] and k != champion:
                selected.setdefault(k, []).append("Former champion")
    return [(entries[k], ", ".join(roles)) for k, roles in selected.items()]


def prepare(rows, cups, include_history=False):
    models = selection(rows, cups, include_history)
    champion = models[0][0]
    step = int(champion["iteration"])
    by_key = {row["key"]: row["iteration"] for row in rows}
    notes = [
        f'Download **siam-{step}.pt** and run `python play.py --model siam-{step}.pt` '
        'to play against the champion.',
        f'Model {step} won the title against model {by_key[champion["against"]]} '
        f'at {champion["sims"]} simulations per move '
        f'({champion["wins"]} W, {champion["draws"]} D, {champion["losses"]} L).',
        "Each PyTorch checkpoint includes the model weights, training configuration, "
        "and optimizer state. The replay buffer starts empty when you resume training.",
        "| File | Selection |\n| --- | --- |",
    ]
    assets, checksums = {}, []
    for row, label in models:
        key = row["key"]
        if not re.fullmatch("[0-9a-f]{64}", key):
            raise ValueError("Invalid arena ID")
        raw = (arena.STORE / (key + ".pt")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != key:
            raise ValueError("Checkpoint does not match the duel result")
        _, iteration = arena.decode(raw)
        name = f"siam-{iteration}.pt"
        if iteration != row["iteration"] or name in assets:
            raise ValueError("Ambiguous model iteration")
        assets[name] = raw
        checksums.append(f"{key}  {name}\n")
        notes.append(f"| `{name}` | {label} |")
    assets["SHA256SUMS"] = "".join(checksums).encode()
    return dict(tag_name=f"champion-{step}", name=f"Siam · Champion {step}",
                body="\n\n".join(notes[:3]) + "\n\n" + "\n".join(notes[3:])), assets


class GitHub:
    """Only use Git's configured HTTPS credentials for this private repository."""
    def __init__(self):
        login = subprocess.run(
            ["git", "-c", "credential.interactive=false", "credential", "fill"],
            input=f"url=https://github.com/{REPO}.git\n\n", text=True, capture_output=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=30)
        if login.returncode:
            raise RuntimeError("GitHub HTTPS authentication unavailable")
        self._auth = "Bearer " + dict(s.split("=", 1) for s in login.stdout.splitlines()
                                     if "=" in s)["password"]

    def request(self, method, path, data=None, *, upload=None):
        host = "api.github.com"
        mime = "application/json"
        if upload:
            host, mime = "uploads.github.com", "application/octet-stream"
            path += "?" + urlencode({"name": upload})
        elif data is not None:
            data = json.dumps(data).encode()
        # Do not forward authorization on redirects.
        conn = http.client.HTTPSConnection(host, timeout=90)
        try:
            conn.request(method, f"/repos/{REPO}{path}", data, {
                "User-Agent": "siam-models", "Content-Type": mime,
                "Accept": "application/vnd.github+json", "Authorization": self._auth})
            response = conn.getresponse()
            if response.status not in (200, 201):
                raise RuntimeError(f"GitHub {method} {path} returned {response.status}")
            return json.load(response)
        finally:
            conn.close()


def verify(asset, data):
    if (asset["state"] != "uploaded" or asset["size"] != len(data)
            or asset.get("digest") != "sha256:" + hashlib.sha256(data).hexdigest()):
        raise ValueError(f'Unexpected asset or digest for {asset["name"]}')


def publish(api, metadata, assets):
    repo = api.request("GET", "")
    if repo["full_name"] != REPO or not repo["private"]:
        raise ValueError("Unexpected repository or visibility")
    tag = metadata["tag_name"]
    releases = api.request("GET", "/releases?per_page=100")
    release = next((r for r in releases if r["tag_name"] == tag), None)
    if release is None:
        release = api.request("POST", "/releases", dict(metadata, draft=True,
                             target_commitish=repo["default_branch"]))
    existing = {a["name"]: a for a in release["assets"]}
    if not release["draft"]:
        # An initial release can also contain earlier champions.
        for name, data in assets.items():
            if name.endswith(".pt"):
                verify(existing[name], data)
        return release["html_url"]
    if existing.keys() - assets.keys() or release["name"] != metadata["name"]:
        raise ValueError("Conflicting draft, refusing to change it")
    path = f'/releases/{release["id"]}'
    for name, data in assets.items():
        asset = existing.get(name)
        if asset is None:
            asset = api.request("POST", path + "/assets", data, upload=name)
        verify(asset, data)
        print("Verified", name, len(data), flush=True)
    released = api.request("PATCH", path, dict(metadata, draft=False, make_latest="true"))
    if released["draft"] or released["tag_name"] != tag:
        raise RuntimeError("Release not published")
    return released["html_url"]


def watch(process):
    """Follow one arena process. Retry failures before advancing past a title."""
    cursor = None
    while True:
        running = process.is_running()
        try:
            rows = arena.history()
            if cursor is None and rows:
                # Check the current champion once, then only new promotions.
                cursor = next(i for i, row in enumerate(rows) if row["key"] == rows[-1]["champion"])
            while cursor is not None and cursor < len(rows):
                row = rows[cursor]
                if row["key"] == row["champion"] and row.get("engine") == "solver-v3":
                    info, files = prepare(rows[:cursor+1], [])
                    print(info["tag_name"], publish(GitHub(), info, files), flush=True)
                cursor += 1
        except Exception as exc:
            if not running:
                raise
            print("Release sync failed, retrying:", type(exc).__name__, flush=True)
        if not running:
            return
        time.sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help=f"Upload to {REPO}")
    parser.add_argument("--include-history", action="store_true",
                        help="Also include solver-v3 champions, highest Elo and cup winners")
    parser.add_argument("--watch-pid", type=int, help="Follow the running arena until it exits")
    args = parser.parse_args()
    torch.set_num_threads(1)
    if args.watch_pid is not None:
        if not args.publish or args.include_history:
            parser.error("--watch-pid requires --publish and excludes --include-history")
        import psutil
        process = psutil.Process(args.watch_pid)
        if not any(arg == "siam.evaluation.arena" or Path(arg).name == "arena.py" for arg in process.cmdline()[1:]):
            parser.error("Expected the PID of the arena")
        print("Following arena", process.pid, flush=True)
        watch(process)
        raise SystemExit(0)
    info, files = prepare(arena.history(), arena.tournaments(), args.include_history)
    print(info["body"], flush=True)
    if args.publish:
        print(publish(GitHub(), info, files))
