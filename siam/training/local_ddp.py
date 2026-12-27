import os
import tempfile
from pathlib import Path
import torch.distributed as dist
import torch.multiprocessing as mp

from siam.training.train import args, train


def worker(rank, world, uri, config):
    os.environ.update(RANK=str(rank), LOCAL_RANK=str(rank), WORLD_SIZE=str(world))
    dist.init_process_group("gloo", init_method=uri, rank=rank, world_size=world)
    try:
        train(config)
    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        uri = (Path(tmp).resolve() / "store").as_uri()
        mp.spawn(worker, args=(2, uri, args()), nprocs=2)
