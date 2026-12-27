"""Cross-check the illustrated rules against the game and all browser translations."""
import json
import re
import unittest

from siam.engine import rules
from siam.engine.game import final_board
from siam.web.page import WEB, render_page


class Guide(unittest.TestCase):
    def setUp(self):
        self.html = render_page().decode("utf-8")
        self.geometry = rules.Geometry()

    def test_examples_are_real_winning_pushes(self):
        rows = re.findall(r'data-line="([.#NESWnesw]+)"', self.html)
        self.assertEqual(len(rows), 4)
        before, after, with_rhino, sideways = rows
        for line, winner in [(before, 0), (with_rhino, 1), (sideways, 0)]:
            # The diagrams show the rightmost three cells of a row.
            board = rules.from_str("." * (25 - len(line)) + line)
            push = f"push {25 - len(line) + line.index('E')} 1"
            self.assertEqual(dict(rules.moves(board, 0, 5, self.geometry))[push], ("end", winner))
            if line == before:
                self.assertEqual(rules.to_str(final_board(board, push, 0))[-len(after):], after)

    def test_two_rocks_need_both_animals(self):
        for direction in "nesw":
            board = rules.from_str("E" + direction + "##." + "." * 20)
            moves = dict(rules.moves(board, 0, 5, self.geometry))
            self.assertEqual("push 0 1" in moves, direction == "e")
            if direction == "e":
                self.assertEqual(rules.to_str(moves["push 0 1"][1])[:5], ".Ee##")

    def test_translations_have_matching_placeholders_and_cover_ui(self):
        translations = {file.stem: json.loads(file.read_text(encoding="utf-8"))
                        for file in (WEB / "locales").glob("*.json")}
        self.assertTrue({"fr", "en", "es", "pirate"}.issubset(translations))
        required = set(re.findall(r'data-(?:t|label|tip)="(\w+)"', self.html))
        required.update(re.findall(r"\bt\('([A-Za-z]+)'", self.html))
        reference = translations["fr"]
        self.assertFalse(required - reference.keys())
        for lang, messages in translations.items():
            self.assertEqual(reference.keys(), messages.keys(), lang)
            for key, text in messages.items():
                with self.subTest(lang=lang, key=key):
                    self.assertTrue(text.strip())
                    self.assertEqual(set(re.findall(r"{\w+}", text)),
                                     set(re.findall(r"{\w+}", reference[key])))
        self.assertNotRegex(self.html, r"{{\w+}}")
