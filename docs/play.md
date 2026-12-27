# Playing Siam

[Back to Siam](../README.md) · [Set up the arena](evaluation.md) · [Analyze a game](#analyze-a-game)

## Play your first game

[Download the champion](https://github.com/OctaveKNG/siam-alphazero/releases/latest) and follow the [quick start](../README.md#play-a-round). If you already have a trained model, run this command from the project folder with the path to its checkpoint.

```bash
python play.py --model runs/siam/latest.pt
```

The board opens at [127.0.0.1:8765](http://127.0.0.1:8765/) on your computer. The game starts in English. Use the globe to change languages at any time. Your browser remembers your choice on this device.

1. **Enter the board.** Elephants go first. Click a red dot on the edge, then an arrow to choose which way your animal faces.
2. **Move or push.** Click one of your animals, then the square you want to move to. The triangle shows which way your animal can push. If an animal occupies an edge square, select that square to see any legal **Push in** options.
3. **Check who gets the win.** When a rock leaves the board, look back along the line. The first animal facing the direction of the push wins for its side. That could be your opponent, even on your turn.

Open **Rules** to see two examples side by side. In the pushing exercise, turn the rhino to see which way it needs to face to help move two rocks. The exercise leaves your position untouched.

**Undo** takes you back to your previous turn. Games against a human have no move limit. The browser keeps the moves until you reload or start a new game. Use **Copy game** first if you want to save them.

## Choose a side and an opponent

Run `python play.py` to play against the bots in your [local arena](evaluation.md). Open the portrait menu next to either animal and select **You** to take that side. Changing players starts a new game.

| Opponent | Level | Preferred model | Default simulations per move |
| --- | --- | --- | ---: |
| Trompinou | Beginner | 1 | 32 |
| Pousse-Caillou | Amateur | 676 | 32 |
| Éléphantôme | Expert | 2,100 | 128 |
| RhinocéRoche | Champion | Local arena champion | 512 |

The menus offer up to four bots. If a preferred model is missing, the game uses the available Elo ratings to choose opponents across a range of strengths. With `--model`, only the specified model is available.

Hover over a portrait to see the model number and its rating, if available. **Rankings** marks the models in play. Each bot keeps the same model for the entire game, even after an undo. If the arena crowns a new champion, RhinocéRoche switches at the start of your next game.

## Share the board

Open the bot’s portrait menu and choose **Two players** to play on the same screen. Player 1 controls the elephants and Player 2 controls the rhinos. Pass the turn after each move. **Undo** takes back one move. Choose a bot in either menu to return to a single-player game.

## Watch the winning move

A dotted line leads from the rock’s exit to the animal that earned the win. That animal receives a crown on its square and becomes the emblem on the summit flag. The winning bot or your controller holds the flag. In a two-player game the flag stands on its own.

The flag keeps waving until you press a key, click or tap anywhere on the page. That first input only reveals the final position. Choose **Replay victory** to watch the celebration again. With reduced motion enabled, the game shows two still frames and waits on the second one. Draws skip the celebration.

## Watch a bot duel

Choose a bot on each side and press **Start**. Press **Pause** to study a position or **One move** to advance a single turn.

- **Simulations** controls how much each bot searches. Choose 32, 128, or 512 for each side. The change takes effect the next time that bot starts thinking.
- **Speed** controls the animations and the delay between moves.
- After 200 moves without a winner, the game ends in a draw. Each player's turn counts as one move. Exhibition games leave the rankings unchanged.

## Analyze a game

**Copy game** puts a JSON record on your clipboard. It includes the moves, the players in elephant–rhino order, and the actual simulation budget for each move. Nothing goes to the training server.

In PowerShell, run this command from the project folder to analyze the copied game.

```powershell
Get-Clipboard -Raw | python -m siam.evaluation.analyse_game
```

You can also save the JSON as `game.json` and run `python -m siam.evaluation.analyse_game game.json`.

The report flags missed forced wins and moves that allow a forced loss when another move survives the search. The `ply` field counts individual turns from 1. The `side` field uses 0 for elephants and 1 for rhinos. A negative proof gives the number of turns until defeat, including the move just played. An alternative may still lose beyond the search horizon.

## Use a checkpoint from another machine

Replace `HOST` with the SSH host and adjust the remote path to match your training run.

```bash
python -m siam.checkpoints.sync HOST:siam-alphazero/runs/first/latest.pt
python play.py
```

Each verified copy gets a timestamped filename in `models/`. Without `--model` or local arena results, the server picks the latest copy at startup. To compare two versions, launch a second server on another port with `python play.py --model other.pt --port 8766`.

## Test the interface

The optional browser tests use Playwright and Chromium. They simulate the server and bot responses while running the actual game rules.

```bash
python -m pip install playwright
python -m playwright install chromium
python -m unittest tests.test_players
```
