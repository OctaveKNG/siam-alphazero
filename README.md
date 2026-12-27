# Siam

**Can you beat RhinocéRoche?** Pick the elephants or the rhinos and take on a bot in a game of Siam. Five animals per side, three rocks in the middle, and just enough room on a 5×5 board to make a terrible mistake.

Push one rock off the board and the game is over. Look back from the rock. The **first animal facing the direction of the push** wins it for its side. That means you can make the final move and still lose.

[Play a round](#play-a-round) · [Meet the bots](#meet-the-bots) · [Download the champion](https://github.com/OctaveKNG/siam-alphazero/releases/latest)

![The elephant player faces RhinocéRoche on move 17 with all three rocks still in play.](docs/screenshots/siam.png)

## Play a round

1. Download or clone this repository. Grab the champion’s `.pt` file from the [latest release](https://github.com/OctaveKNG/siam-alphazero/releases/latest) and save it as `champion.pt` next to `play.py`.
2. From the project folder, run these two commands with Python 3.11 or 3.12.

```bash
python -m pip install -r requirements.txt
python play.py --model champion.pt
```

The game opens in your browser. **English** is the default language. Use the globe to switch to **French**, **Spanish**, or **Pirate** (French pirate slang). If you pick Pirate, keep an eye on the rhino in the logo.

**Elephants go first.** Pick a red dot on the edge, then an arrow to tell your elephant which way to face. Open **Rules** and try turning the rhino until you can push two rocks at once. Your game will be right where you left it.

Playing with a friend? Choose [**Two players**](docs/play.md#share-the-board) in the bot’s menu to share the board. Watch which animal gets the crown when the rock falls.

## Meet the bots

Start with **Trompinou**, take on **Pousse-Caillou**, then see if you can get past **Éléphantôme**. The crown belongs to **RhinocéRoche**. Give a bot **32** simulations for a quick reply or **512** to let it think.

| Pick a rival | Spot the winning push | Watch a bot duel |
| --- | --- | --- |
| ![Player menu with all four portraits and difficulty levels](docs/screenshots/opponents.png) | ![The same push gives a different winner when the rhino turns](docs/screenshots/rules.png) | ![Éléphantôme and RhinocéRoche face off with playback controls](docs/screenshots/duel.png) |

Want to see how the bots do it? Put a bot on each side and press **Start**. Hit **Pause** just before a big push, guess what happens next, then press **One move** to find out.

The quick start loads a single opponent. With several bots ranked in your [local arena](docs/evaluation.md), run `python play.py` to unlock up to four opponents in the player menus.

## Behind the board

Learn [how to play and analyze a game](docs/play.md), [run a tournament](docs/evaluation.md#tournaments), or [see which side won more often](results/README.md#which-side-won-more-often).

Curious how the bots learn? Explore [the game engine](docs/engine.md) or [train your own opponent](docs/training.md).

[MIT license](LICENSE) · [Jersey 15 font license](siam/web/assets/OFL-Jersey15.txt)
