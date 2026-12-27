"""Fetch one complete checkpoint from the training machine into a new local file."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess

import torch

from az import Net


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="SSH host and path, e.g. host:siam-alphazero/runs/first/latest.pt")
    source = parser.parse_args().source
    dest = Path(__file__).parent / "models"
    dest.mkdir(exist_ok=True)
    name = datetime.now(timezone.utc).strftime("siam-%Y%m%d-%H%M%S-%f")
    temp = dest / (name + ".tmp")
    with temp.open("xb") as f:
        subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                        source.split(":", 1)[0], "cat", safe_path(source)], stdout=f, check=True)
    state = torch.load(temp, map_location="cpu", weights_only=True)
    cfg = state["config"]
    Net(cfg["width"], cfg["blocks"]).load_state_dict(state["model"])
    path = temp.with_suffix(".pt")
    temp.rename(path)
    print(path, "iteration", state["iteration"])


def safe_path(source):
    import re
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9@.-]*:[a-zA-Z0-9_./-]+", source):
        raise ValueError("Expected host:path")
    return source.split(":", 1)[1]


if __name__ == "__main__":
    main()
