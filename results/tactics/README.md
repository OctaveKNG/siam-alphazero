# How far ahead do the five bots see?

[Download the five models](https://github.com/OctaveKNG/siam-alphazero/releases/tag/champion-31614) · [Positions, answers and decisions](positions.jsonl) · [Reproduce the test](../../docs/evaluation.md#tactical-depth)

At 512 simulations, **all five bots found all 250 forced wins and all 250 defences at each of one, three and five plies**. At seven plies, every bot missed some of both. Model 24,000 found the most seven-ply wins. Model 32,000 stopped the most seven-ply threats.

A ply is one player's turn. A five-ply win means I move, you reply, I move, you reply, I win at the latest. A five-ply threat means I must act now to stop you winning within your next three turns. That test includes my defensive move, for **six plies from the current board**.

## How much does search help?

Each cell gives the percentage of correct first moves out of 1,250 decisions. The same 250 positions were presented to each of five models. Every bot received the same puzzles at every setting.

| Decision method | Win in 1 | Win in 3 | Win in 5 | Win in 7 | Stop 1 | Stop 3 | Stop 5 | Stop 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Policy alone | 95.28% | 92.40% | 69.60% | 59.92% | 98.08% | 71.20% | 74.48% | 79.52% |
| 32 simulations | 100% | 100% | 85.44% | 71.76% | 100% | 100% | 87.20% | 86.40% |
| 128 simulations | 100% | 100% | 100% | 76.72% | 100% | 100% | 90.80% | 89.28% |
| 512 simulations | 100% | 100% | 100% | 82.16% | 100% | 100% | 100% | 91.52% |

The policy alone picks the highest-scored legal move. The game uses MCTS and a [native tactical solver](../../docs/engine.md#tactical-search). The solver checks four plies at 32 simulations, five at 128 and six at 512. This explains why the bots start finding every five-ply win one setting before they stop every five-ply threat. The Python fallback checks four plies at all budgets.

## Seven-ply tactics at 512 simulations

| Model | Wins found | Success | Threats stopped | Success |
| --- | ---: | ---: | ---: | ---: |
| 31,614 · arena champion | 200/250 | 80.0% | 229/250 | 91.6% |
| 32,000 · highest Elo | 204/250 | 81.6% | **232/250** | **92.8%** |
| 30,114 | 206/250 | 82.4% | 228/250 | 91.2% |
| 27,860 | 206/250 | 82.4% | 225/250 | 90.0% |
| 24,000 · tournament winner | **211/250** | **84.4%** | 230/250 | 92.0% |

### Can a missed win still be winning?

**95 of the 223 missed seven-ply attacks at 512 simulations still force a win in nine plies.** After the selected move, we enumerated all legal replies and checked whether each left the original attacker a win within the next seven plies. These counts include 20 of the champion's 50 misses. None of the 223 moves gave the opponent a forced win in their next seven plies.

| Model | Win within 7 | Additional wins within 9 | Unresolved at 9 |
| --- | ---: | ---: | ---: |
| 31,614 | 200 | 20 | 30 |
| 32,000 | 204 | 19 | 27 |
| 30,114 | 206 | 19 | 25 |
| 27,860 | 206 | 19 | 25 |
| 24,000 | 211 | 18 | 21 |

These 250 positions per model all had a seven-ply win available. The follow-up measures how often the chosen line takes longer. An unresolved move may win further ahead. A successful defence can also lose later. Small differences between models on 250 examples do not establish an overall playing-strength ranking.

## Two positions all five bots missed

At 512 simulations, **30 attacks and 9 defences** stumped all five bots. We also replayed both examples below individually using the game's single-board search and reproduced all ten choices. Each diagram shows the original sides. E represents an elephant, R a rhino, and ◆ a rock. Arrows indicate facing.

### Rhinos to move · line 1,338

|   | a | b | c | d | e |
|---|:-:|:-:|:-:|:-:|:-:|
| 5 | · | · | · | · | · |
| 4 | · | · | E↓ | · | · |
| 3 | · | ◆ | R↓ | ◆ | · |
| 2 | · | · | E→ | · | R← |
| 1 | E↓ | ◆ | R← | R↑ | E← |

Of 74 legal moves, **moving the rhino from e2 to e3 facing west** is the only one that guarantees a win within seven plies. Four bots entered at a2 facing south. Model 27,860 pushed west from c1. Neither choice forces a win within the deadline.

### Elephants to move · line 78

|   | a | b | c | d | e |
|---|:-:|:-:|:-:|:-:|:-:|
| 5 | · | · | E↓ | R↓ | · |
| 4 | · | · | R↓ | R→ | · |
| 3 | · | E↓ | ◆ | ◆ | · |
| 2 | · | E→ | · | · | · |
| 1 | E→ | R→ | ◆ | · | · |

All five pushed south from b3. The rhinos can then **push in from c5 facing south** to force a win within seven plies. Just two of the 90 legal choices stop the threat. Move the elephant from b2 to c2 facing south, or turn the elephant on b3 to face east.

## What counts as a hit?

- **Attack.** The player to move can force a win within exactly the indicated shortest horizon against the most stubborn defence. Every first move preserving that bound is accepted.
- **Defence.** If the opponent could move on the original board, their shortest forced win would have the indicated depth. This hypothetical turn identifies the threat. All actual lines use legal moves. The player to move has no forced win of their own within that horizon. At least one legal move stops all such wins, and at least one leaves the threat intact. A move handing the opponent the game immediately fails.
- **Scope.** The score concerns the first decision. The oracle checks every relevant reply, including pushes from reserve and pushes that give the other player the win. The bot does not get credit for relying on a future opponent mistake.

## Sampling and checks

We generated 2,000 distinct positions with 125 turns for each side in each of the eight groups. Positions came from new legal trajectories of up to 48 plies, independent of all five policies. The generator picked a random nonterminal push with probability 0.55 when available, otherwise a random nonterminal move. It shuffled positions with a rock on the rim, kept at most one per trajectory, favoured short tactics while filling quotas, and accepted at most half the legal moves as solutions. Rotations and reflections were deduplicated after normalizing the side to move.

The benchmark deliberately concentrates on tactics. Its success rates depend on the sampled positions. For instance, a uniformly random legal move solves about 8.2% of three-ply defences and 17.0% of seven-ply defences. Each model saw the same positions, so 1,250 decisions in a cell represent 250 distinct tests. Zero observed misses alone cannot prove perfect play on every legal position.

The evaluation ran on CPU in batches of 16 with fresh trees, no exploration noise and the native solver. All 40,000 choices were checked for legality and matched to the published checkpoint hashes. The generator uses bounded minimax with the native legal move generator. A second calculation replayed the histories, expanded the longer lines with the Python rules and checked the answers using the engine's shorter tactical proofs. Both calculations share some native routines.

In [positions.jsonl](positions.jsonl), each line is one puzzle. The two example numbers above are one-based line numbers. `moves` is the legal history from the starting position. `board` uses the engine's normalized convention, with uppercase letters for the player to move. `answers` contains every accepted first move. For each model, `picks` lists the policy alone followed by the moves at 32, 128 and 512 simulations.
