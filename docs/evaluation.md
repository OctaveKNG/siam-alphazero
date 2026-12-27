# Arena, tournaments, and model releases

[Back to Siam](../README.md) · [Play a game](play.md) · [Training](training.md) · [Tournament results](../results/README.md)

## Play against several bots locally

1. Create a `models/` directory in the project root. Download the [current champion](https://github.com/OctaveKNG/siam-alphazero/releases/latest) and some [earlier opponents](https://github.com/OctaveKNG/siam-alphazero/releases/tag/champion-11100). Put the files in `models/` with their original `siam-*.pt` names. Each release includes a `SHA256SUMS` file for checking downloads.
2. Run the arena to rank the models. Each duel takes 64 games. The [native solver](engine.md#tactical-search) can speed this up.
3. When the arena finishes, start the game without `--model`.

```bash
python -m siam.evaluation.arena
python play.py
```

Each player menu offers the local champion and up to three lower-rated opponents. Keep `models/arena/` between sessions to retain the rankings.

## How the arena picks a champion

The first model takes the title by default. Each challenger then faces the reigning champion on 32 new openings. Each opening fixes the first two turns. The models play it twice, switching sides, for 64 games in total.

- Each move gets 96 simulations with no exploration noise.
- A win earns one point. If neither side wins within 200 individual turns, each gets half a point.
- The challenger needs at least **55% of the points** to take the title. A narrow match win can leave the champion in place.

The highest Elo rating and the title can belong to different models. Ratings come from a regularized Bradley–Terry model fitted to the full match history and centered on 1,500. The history includes older duels played with 32 simulations per move. Ratings cover only evaluated models and depend on the openings and search budgets used.

## Follow an ongoing training run

Run one evaluator in a separate terminal on the computer where you play. Replace `HOST` and the path with your SSH host and the location of the training checkpoint.

```bash
python -m siam.evaluation.arena --source HOST:siam-alphazero/runs/fleet/latest.pt
```

The evaluator processes local `models/siam-*.pt` files first, then checks the remote checkpoint every 120 seconds after each evaluation. If SSH fails, it keeps the results and retries on the next cycle. Leave the evaluator running for continued synchronization. Without `--source`, it processes only local checkpoints.

Run `python play.py` in another terminal. The game keeps the same opponent until your next game, even if a challenger wins the title. Git ignores local weights, logs, and the arena records under `models/arena/`.

## Tactical depth

[See the five models' results and two examples](../results/tactics/README.md)

From the repository root, summarize the saved decisions without downloading weights.

```bash
python -m siam.evaluation.tactical --cases results/tactics/positions.jsonl
```

A3 counts three-ply attacks. D3 counts parries against an opponent's three-ply threat, so the search has to include the defensive move as a fourth ply. The other depths use the same convention. Budget zero evaluates the raw policy over legal moves.

To run a new model, [build the native game solver](engine.md#tactical-search) and download a [checkpoint](https://github.com/OctaveKNG/siam-alphazero/releases/tag/champion-31614). Pass one or more files after `--models`. Each decision is written to standard output as JSON and the scores appear on standard error.

```bash
python -m siam.evaluation.tactical --cases results/tactics/positions.jsonl --models siam-31614.pt --budgets 0 32 128 512
```

Keep the default batch size of 16 for comparison with the published run. Floating-point differences between computers can affect close decisions. Check that the run reports `native solver: True` to match the proof depths used here.

### Generate or verify solutions

Only generating new positions or using `--verify` to recompute the answer sets requires the additional benchmark library. On Linux, build it with

```bash
g++ -std=c++17 -O3 -shared -fPIC siam/evaluation/forcing.cpp -o siam/evaluation/siam_force.so
```

On Windows with Zig 0.13, use

```powershell
zig c++ -std=c++17 -O3 -fno-exceptions -fno-rtti -nostdlib++ -shared siam/evaluation/forcing.cpp -o siam/evaluation/siam_force.dll
```

For a small test on Linux, generate four cases per group and evaluate one checkpoint.

```bash
python -m siam.evaluation.puzzles --count 4 --depth 5 --seed 9811 > puzzles.jsonl
python -m siam.evaluation.tactical --cases puzzles.jsonl --verify --models siam-31614.pt
```

The published set concatenates seeds 9811 through 9835 in order, each with `--count 10 --depth 7`. The inputs include each game's legal history. Replay and symmetry checks run before evaluation, even without the benchmark library.

## Tournaments

[See the first tournament and win rates by side](../results/README.md)

Eight frozen models play a round robin using MCTS-Solver. All 28 matchups use the same 32 openings, with two preset moves per opening. The players switch sides for the second game of each pair. The tournament uses 96 simulations per move, no search noise, and the same scoring and 200-turn limit as the arena.

Ties go first to the player with more points against the other tied players, then to the player with more wins, then to the earlier model.

### Run a tournament on shared storage

Run one worker per matchup with a distinct `RANK` from 0 to 27. Replace `ROOT` with the distributed training directory that holds `opponents/step-*.pt`.

```bash
python -m siam.evaluation.tournament ROOT RANK
```

Workers wait for the required snapshots. After the first tournament at iteration 2,200, the top four face four new models at iteration 4,000. The process repeats every 4,000 iterations through 32,000.

Reports go into `cups/` and results by side into `sides/`. To reconstruct an earlier matchup, run `python -m siam.evaluation.tournament ROOT RANK --replay 2200`. The replay checks that the score matches the original before saving the breakdown.

### View rankings in the game

On the computer where you play, run these commands in separate terminals. Replace `HOST` and the remote path with your training setup.

```bash
python -m siam.evaluation.arena --cups --source HOST:siam-alphazero/runs/fleet/marathon/latest.pt
python play.py
```

Open **Rankings** to switch between **Tournaments** and **Elo & duels**. The arena evaluates any tournament winner it has yet to test. That winner still needs 55% of the points against the champion to take the title.

To compare two models from the initial board with the strongest search setting in the interface, run the following command.

```bash
python -m siam.evaluation.standard_duel model-a.pt model-b.pt
```

The command plays two games at 512 simulations per move, switching sides for the second game. It prints one JSON record per game.

## Prepare a champion release

On the arena machine, preview the release notes and verify the selected files offline.

```bash
python -m siam.checkpoints.publish
```

The one-time `--include-history` option adds earlier solver-v3 champions, the highest-rated model, and tournament winners. Wait until the arena has evaluated every tournament winner before using it.

### Private repository publishing

**The publisher requires the configured repository to be private.** It refuses uploads while `OctaveKNG/siam-alphazero` is public. Offline preparation and downloads of existing releases still work.

When the repository is private, the following command uses the Git HTTPS credentials configured on the arena machine. It checks each local file and each uploaded asset before publishing the draft. A retry reuses files that already passed verification.

```bash
python -m siam.checkpoints.publish --publish
```

To follow an active arena, replace `PID` with the process ID of `siam.evaluation.arena`.

```bash
python -m pip install psutil
python -m siam.checkpoints.publish --publish --watch-pid PID
```

The watcher checks the current champion, then creates a separate release for each new promotion. It stops when the arena exits. Training and duels can continue if GitHub is unavailable.
