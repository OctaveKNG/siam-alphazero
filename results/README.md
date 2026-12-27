# Tournament at iteration 2,200

[Back to Siam](../README.md) · [Tournament format](../docs/evaluation.md#tournaments) · [Tactical depth of the latest five bots](tactics/README.md)

**Model 2,100 won with 300 points out of 448.** Models 2,200 and 2,000 finished with identical records. Model 2,200 took second place by winning their head-to-head match 37–27.

| Place | Iteration | Wins | Draws | Losses | Points |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2,100 | 295 | 10 | 143 | 300 |
| 2 | 2,200 | 284 | 6 | 158 | 287 |
| 3 | 2,000 | 284 | 6 | 158 | 287 |
| 4 | 1,900 | 261 | 7 | 180 | 264.5 |
| 5 | 1,800 | 211 | 5 | 232 | 213.5 |
| 6 | 1,600 | 201 | 7 | 240 | 204.5 |
| 7 | 1,300 | 191 | 8 | 249 | 195 |
| 8 | 1,000 | 40 | 1 | 407 | 40.5 |

## Which side won more often?

Elephants moved first and won **74.0% of games between the top four models**. They won a majority in each of the six matchups. Across 192 pairs of games with sides reversed, elephants won both games in 104 pairs. Rhinos swept 11 pairs.

| Matchup | Games | Elephant wins | Rhino wins | Draws |
| --- | ---: | ---: | ---: | ---: |
| 1,900 vs. 2,000 | 64 | 46 | 16 | 2 |
| 1,900 vs. 2,100 | 64 | 47 | 16 | 1 |
| 1,900 vs. 2,200 | 64 | 46 | 16 | 2 |
| 2,000 vs. 2,100 | 64 | 52 | 9 | 3 |
| 2,000 vs. 2,200 | 64 | 49 | 15 | 0 |
| 2,100 vs. 2,200 | 64 | 44 | 18 | 2 |
| **Top four** | **384** | **284 (74.0%)** | **90 (23.4%)** | **10 (2.6%)** |
| Full tournament | 1,792 | 1,183 (66.0%) | 584 (32.6%) | 25 (1.4%) |

Every matchup used the same 32 openings, each with two fixed moves. The models played each opening twice, switching sides and using 96 simulations per move. Games still undecided after 200 individual turns counted as draws. The percentages describe these models and openings. They cannot establish a theoretical first-player advantage in Siam.

## Standard starting position at 512 simulations

The top four also played each other from the initial board with no forced opening. Each model played both sides against each of the other three.

In these 12 games, elephants won eight and rhinos won three. The remaining game, between models 2,000 and 1,900, ended in a draw. From move 18 onward, the bots repeated a sequence of four turns in place until the move limit. These 12 games are separate from the tournament totals.

## Game records

- [Standings and all 28 matches](tournament-02200.json) — Each entry in `matches` lists both iteration numbers followed by the first model’s wins, draws, and losses.
- [Results by side](sides-02200.jsonl) — Replaying all 28 matches on the same machines reproduced every score. Each pair of entries in `winners` represents one opening. The first model plays elephants in the first game, then the models switch sides.
- [All 12 games from the starting position](standard-02200.jsonl) — Each record includes both opponents and the move sequence.

In both JSONL files, `0` means an elephant win, `1` a rhino win, and `null` a draw at the move limit.
