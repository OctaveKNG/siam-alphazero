"""Assemble the local interface without a build step or external requests."""
from pathlib import Path
import base64
import json

WEB = Path(__file__).parent
SCRIPTS = ("i18n", "art", "players", "motion", "summit", "ranking", "guide", "game")


def render_page():
    def read(name):
        return (WEB / name).read_text(encoding="utf-8").strip()

    languages = {p.stem: json.loads(p.read_text(encoding="utf-8"))
                 for p in sorted((WEB / "locales").glob("*.json"))}
    css = read("styles/game.css") + "\n" + read("styles/guide.css")
    font = base64.b64encode((WEB / "assets/jersey15.woff2").read_bytes()).decode()
    js = "\n\n".join(read(f"scripts/{name}.js") for name in SCRIPTS)
    page = (read("index.html")
            .replace("{{logo}}", read("assets/siam.svg"))
            .replace("{{tricorn}}", read("assets/tricorn.svg"))
            .replace("{{guide}}", read("guide.html"))
            .replace("{{styles}}", css.replace("{{woff2}}", font))
            .replace("{{languages}}", json.dumps(languages, ensure_ascii=False).replace("</", "<\\/"))
            .replace("{{scripts}}", js))
    return (page + "\n").encode("utf-8")
