"""Replay a game and select the next move in the original board coordinates."""
import numpy as np

from siam.engine.az import GEO, action, search
from siam.engine import rules as r


def final_board(board, label, player):
    # The rules engine returns only the winner on terminal moves. Reconstruct
    # the displaced line from that already validated action for the UI.
    kind, square, facing = label.split()
    square, facing = int(square), int(facing)
    result = list(board)
    if kind == "push":
        piece = result[square]
        result[square] = 0
        square = GEO.step[square][facing]
    else:
        piece = r.animal(player, facing)
    while square is not None:
        piece, result[square] = result[square], piece
        square = GEO.step[square][facing]
    if piece != r.ROCK:
        raise ValueError("Terminal move must eject a rock")
    return tuple(result)


def position(history):
    board = r.initial_board()
    moves = dict(r.moves(board, 0, 5, GEO))
    winner = None
    for i, label in enumerate(history):
        kind, result = moves[label]
        if kind == "end":
            winner = result
            board = final_board(board, label, i % 2)
            moves = {}
        else:
            board = result
            moves = dict(r.moves(board, (i + 1) % 2, 5, GEO))
    return board, moves, winner


def respond(data, model, iteration):
    history = data["moves"]
    board, moves, winner = position(history)
    if moves and data.get("bot"):
        b = r.swap_colours(board) if len(history) % 2 else board
        sims = int(data["bot"])
        if sims not in (32, 128, 512):
            raise ValueError
        root, = search(model, [b], "cpu", sims, np.random.default_rng(), noise=False)
        best = root.ids[root.n.argmax()]
        history.append(next(m for m in moves if action(m) == best))
        board, moves, winner = position(history)
    return dict(board=board, legal=list(moves), winner=winner, moves=history, iteration=iteration)
