"""Local UI for Siam. No network service outside localhost."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

import torch

from siam.engine.az import Net
from siam.engine.game import respond
from siam.evaluation import arena
from siam.paths import MODELS
from siam.web.page import render_page


def ranking():
    rows = arena.history()
    if not rows:
        return {}
    scores = arena.leaderboard(rows)
    best = rows[-1]["champion"]
    return dict(champion=best, scores=scores, last=rows[-1])


def choose(data, table, fallback, step):
    if not table:
        return fallback, step, None, None
    # Clients can only request IDs in the evaluated roster, never a path.
    key = data.get("opponent") or table["champion"]
    score = table["scores"][key]
    return arena.model(key), score["iteration"], key, score["elo"]


class Handler(BaseHTTPRequestHandler):
    def send(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/ranking":
            table = ranking() if self.server.live else {}
            if table:
                table["cups"] = arena.tournaments()
            return self.send(json.dumps(table).encode(), "application/json")
        if self.path != "/":
            return self.send_error(404)
        self.send(render_page(), "text/html")

    def do_POST(self):
        if (self.path != "/turn" or self.headers.get("Origin") != self.server.url
                or self.headers.get("Content-Type") != "application/json"):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length < 65536:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or not isinstance(data.get("moves"), list):
                raise ValueError
            table = ranking() if self.server.live else {}
            net, step, key, elo = choose(data, table, self.server.net, self.server.step)
            result = respond(data, net, step)
            result.update(opponent=key, elo=elo)
        except (ValueError, KeyError, TypeError):
            return self.send_error(400)
        self.send(json.dumps(result).encode(), "application/json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    live = args.model is None
    if live and arena.history():
        args.model = arena.STORE / (ranking()["champion"] + ".pt")
    if args.model is None:
        models = sorted(MODELS.glob("siam-*.pt"))
        if not models:
            parser.error("Provide --model or run python -m siam.checkpoints.sync")
        args.model = models[-1]
    ckpt = torch.load(args.model, map_location="cpu", weights_only=True)
    cfg = ckpt["config"]
    net = Net(cfg["width"], cfg["blocks"])
    net.load_state_dict(ckpt["model"])
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.live = live
        server.net = net.eval()
        server.step = ckpt["iteration"]
        server.url = f"http://127.0.0.1:{server.server_port}"
        print(server.url, "iteration", server.step, flush=True)
        if not args.no_browser:
            webbrowser.open(server.url)
        server.serve_forever()


if __name__ == "__main__":
    main()
