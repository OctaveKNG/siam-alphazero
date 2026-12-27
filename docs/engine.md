# Game engine and search

[Back to Siam](../README.md) · [Training](training.md) · [Tournaments](evaluation.md#tournaments)

## Game rules

- The board has 5 rows and 5 columns. Rocks start on b3, c3, and d3. Each side has five animals in reserve. Elephants move first.
- All 64 opening moves are legal. An animal on the edge can return to its reserve as often as the player likes.
- A push needs at least one point of net strength and at least one point per rock in the line. An animal facing the push adds one point, one facing against it subtracts one, and a sideways animal contributes zero. Both sides count.
- When a rock leaves the board, trace the line back from the rock. The first animal facing the direction of the push wins for its side, even if the other player made the move.

A **ply** is one player's turn. Repetition never ends a game automatically. Self-play uses a configurable cap of 200 plies by default. A game that reaches the cap without a winner has an outcome of zero. The `E/R/cap` log field counts elephant wins, rhino wins, and games that reached the cap. If most games hit the cap, consider increasing `--limit`. Use [matches with sides reversed](evaluation.md#how-the-arena-picks-a-champion) to measure playing strength.

## How the network sees a position

The engine always represents the player to move as side 0. Ten binary input planes encode empty squares, rocks, and the eight combinations of animal and direction.

The default network has five residual blocks with 64 channels and GroupNorm. It predicts a scalar value through a tanh output and a policy over 33 possible actions per square.

| Policy channels | Action |
| --- | --- |
| 0–3 | Enter facing one of four directions |
| 4–7 | Push in from outside the board |
| 8–11 | Turn in place |
| 12–15 | Push forward |
| 16 | Exit to the reserve |
| 17–32 | Choose a movement direction and a final facing direction |

Search and policy cross-entropy both mask illegal moves. The policy target is the distribution of search visits. The value target is the game outcome from the current player's perspective, unless the solver proves the result at that position. A proven position uses its exact value. Training minimizes the sum of policy cross-entropy and mean squared value error.

## Search and self-play

Monte Carlo tree search uses PUCT with an exploration constant of 1.5. Each simulation can contribute one leaf from each active game to a single network evaluation. Search caches evaluations within a call. When both sides use the same network, self-play reuses the subtree for the chosen move.

The engine takes an immediate win when possible and avoids allowing an immediate reply that wins if a defense exists. Tests compare the tactical detector with the reference rules for both sides.

Self-play varies the openings and early moves to collect a broader range of positions.

- **Openings.** Half the games in an even batch start from the standard board. The rest start after 2, 4, or 6 random legal moves. These opening moves contribute no training targets.
- **Root exploration.** On an unsolved root, self-play mixes 65% network prior, 25% Dirichlet noise (α = 0.15), and 10% uniform probability across the allowed moves.
- **Move sampling.** By default, the first 10 plies mix 88% of the visit probabilities raised to the power 0.75 and renormalized with 12% uniform selection among tactical candidates. Plies 11–20 use the visit distribution directly. After that, the engine selects the most visited move. The policy target keeps the original visit distribution throughout.

## Tactical search

The Python solver works out of the box and checks up to four plies at the root. Build the optional native solver for faster checks and a deeper search at higher simulation budgets. Run the build command from the project root.

### Linux

```bash
g++ -std=c++17 -O3 -shared -fPIC siam/engine/proof.cpp -o siam/engine/siam_proof.so
```

### Windows

Use PowerShell with Zig 0.13 on your `PATH`.

```powershell
zig c++ -std=c++17 -O3 -fno-exceptions -fno-rtti -nostdlib++ -shared siam/engine/proof.cpp -o siam/engine/siam_proof.dll
```

### Check the solver

```bash
python -c "from siam.engine import proof; print(bool(proof.NATIVE))"
```

The command prints `True` when the native library loads. Set `SIAM_PYTHON_ONLY=1` to force the Python implementation.

| Simulations per move | Native search depth at the root |
| --- | --- |
| Below 128 | 4 plies |
| 128–511 | 5 plies |
| 512 or more | 6 plies |

The first ply is the move being considered. At depth four, the solver can refute a move if the opponent can force a win in the next three plies. Depth five also catches forced wins for the current player. Depth six can spot moves that give the opponent a forced win in five.

One proven winning move proves a win for the position. Proving a loss requires refuting every legal move. If a branch loops back to a position already on the path, the search assigns a neutral estimate and leaves the result unproven.

## Data augmentation

Each time `siam.training.train.batch` samples a position from the replay buffer, it independently picks one of the eight symmetries of the square with equal probability, including the identity. It transforms squares, animal directions, moves, visit probabilities, and the mask of illegal actions together.

The value from the player's perspective stays the same. Augmentation needs no extra replay storage. [Symmetry tests](../tests/test_symmetry.py) check all six move types against the rules. Tournaments and human games use the original board coordinates.
