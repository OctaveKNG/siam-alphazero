# Training a Siam bot

[Back to Siam](../README.md) · [Engine and build instructions](engine.md) · [Evaluation](evaluation.md)

Run commands from the repository root. Keep each experiment in its own directory under `runs/`. To play against a trained bot right away, see the [quick start](../README.md#play-a-round).

## Check your setup

Use Python 3.11 or 3.12 in a dedicated environment. On an NVIDIA machine, first install a [CUDA build of PyTorch](https://pytorch.org/get-started/locally/) that matches your setup.

```bash
python -m pip install -r requirements.txt
python -c "import torch; print(torch.__version__, torch.cuda.device_count())"
python -m unittest -v
python train.py --cpu --iterations 1 --games 2 --sims 4 --limit 12 --updates 2 --batch 8 --out runs/smoke
```

Check that the reported GPU count matches your setup. The last command deliberately runs one small iteration on the CPU. Check for `runs/smoke/latest.pt` before starting a longer run.

## Train on one machine

For a single GPU, run `python train.py --out runs/solo`. The trainer falls back to the CPU when CUDA is unavailable.

| Setting | Default per process |
| --- | ---: |
| Self-play games per iteration | 32 |
| Simulations per move | 96 |
| Replay buffer capacity | 100,000 positions |
| Positions per update | 128 |
| Maximum AdamW updates per iteration | 32 |

The trainer limits updates to about two samples per fresh position, with a minimum of one batch per iteration. Distributed training uses the average number of fresh positions across processes. Run `python train.py --help` for all options.

### Multiple GPUs on Linux

This example uses two GPUs. Set `--nproc-per-node` to the number of visible GPUs.

```bash
torchrun --standalone --nproc-per-node=2 train.py --games 32 --sims 96 --iterations 1000 --out runs/siam
```

Each process runs a separate set of games, maintains its own replay buffer and uses one GPU. PyTorch DistributedDataParallel (DDP) synchronizes gradients after each backward pass. The trainer uses NCCL when available on CUDA.

Move generation and tree search still run on the CPU. Try several values of `--games` and compare positions per second before committing to a long run. The [native solver](engine.md#tactical-search) can help if CPU search limits throughput.

### Two processes on Windows

If `torchrun` fails because libuv is unavailable, the local two-process launcher uses Gloo and a temporary file. Try a short CPU run first.

```bash
python -m siam.training.local_ddp --cpu --iterations 1 --games 2 --sims 3 --limit 8 --updates 2 --batch 8 --out runs/ddp
```

### Resume a run

Rank zero atomically replaces `latest.pt` after every iteration. To continue the two-GPU example up to **2,000 total iterations**, run the following command.

```bash
torchrun --standalone --nproc-per-node=2 train.py --out runs/siam --resume runs/siam/latest.pt --iterations 2000
```

Keep `--width` and `--blocks` consistent with the checkpoint. Resuming restores the weights and optimizer, including its learning rate. The replay buffer starts empty. The checkpoint records the original configuration, but you need to supply other nondefault options again. The training trajectory can therefore change after a restart.

## Train across machines with shared storage

Create a fresh, private batch directory on shared storage. Use one learner and give each self-play worker on a host a distinct nonnegative number. Reserve the shared checkpoint path for this run.

The example assumes an existing `runs/mixed/` directory and a compatible checkpoint at `runs/seed.pt` with 64 channels and five residual blocks. Choose a target iteration above the checkpoint's current iteration.

Start the learner in one terminal.

```bash
python -m siam.training.fleet runs/mixed learn --resume runs/seed.pt --latest runs/mixed/latest.pt --target 1000
```

While the learner runs, start a worker in another terminal. Repeat with a different number for each additional worker on that host.

```bash
python -m siam.training.fleet runs/mixed 0 --latest runs/mixed/latest.pt
```

Each worker uses one CPU thread and 96 simulations per move. The learner restores the network and AdamW state, sets the learning rate to 0.0005, and starts with an empty replay buffer. Add `--device cuda` to the learner command for GPU updates. The learner discards batches more than 32 model versions behind.

### Play against earlier models

Place compatible checkpoint copies in the batch directory's `opponents/` subdirectory. Workers refresh the list every ten batches. When earlier models are available, a worker selects one for about a quarter of its batches and assigns sides at random. Only decisions made by the current network enter the replay buffer. The learner saves a snapshot in `opponents/` every 100 iterations.

Up to one sixth of a minibatch comes from tactical positions. These include forced wins in three plies and unresolved positions with at most four remaining candidates. Proven positions get an exact value target. The others use the game outcome.

### Read the training log

Each JSON line reports cumulative `games` and `positions` since the run resumed. The `standard_*` and `varied_*` fields cover the current iteration, separating games by opening type. They track wins by side, games that hit the move limit, and total plies excluding the random openings.

Use `tactical`, `plies`, and `historical_games` to monitor the mix of training data. Self-play outcomes help identify imbalances. To compare playing strength, run [duels with the sides reversed](evaluation.md#how-the-arena-picks-a-champion).
