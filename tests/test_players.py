"""Optional Chromium tests of the game UI using the real rules and scripted bot moves."""
from pathlib import Path
import unittest

from siam.engine.game import position
from siam.web.page import render_page

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Install Playwright and Chromium for the interface tests")
class Players(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = sync_playwright().start()
        cls.addClassCleanup(engine.stop)
        if not Path(engine.chromium.executable_path).is_file():
            raise unittest.SkipTest("Playwright Chromium is not installed")
        cls.browser = engine.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.champion = "champ"
        self.calls = []
        self.page.route("http://127.0.0.1:8765/**", self.serve)
        self.page.goto("http://127.0.0.1:8765/")
        self.page.wait_for_selector("#board button")

    def serve(self, route):
        url = route.request.url
        scores = {key: dict(iteration=n, elo=elo) for key, n, elo in [
            ("first", 1, 900), ("second", 676, 1300), ("third", 2100, 1500),
            ("champ", 8000, 1600), ("later", 9000, 1650)]}
        if url.endswith("/ranking"):
            route.fulfill(json=dict(scores=scores, champion=self.champion, last={}, cups=[]))
        elif url.endswith("/turn"):
            data = route.request.post_data_json
            key = data.get("opponent") or self.champion
            moves = data["moves"]
            if data["bot"]:
                self.calls.append((key, data["bot"]))
                # The elephant pushes the central rock out along the c-file.
                line = ["enter 2 0", "enter 19 0", "move 2 7 0", "rotate 19 1",
                        "push 7 0", "rotate 19 0", "push 12 0", "rotate 19 1", "push 17 0"]
                moves.append(line[len(moves)])
            board, legal, winner = position(moves)
            route.fulfill(json=dict(board=board, legal=list(legal), winner=winner,
                                    moves=moves, opponent=key, **scores[key]))
        else:
            route.fulfill(body=render_page(), content_type="text/html; charset=utf-8")

    def pick(self, side, profile):
        self.page.click(f"#{side} .pick")
        self.page.click(f"#{side} [data-profile='{profile}']")
        self.page.wait_for_function("!busy && state.moves.length===0 || !busy && me===1 && state.moves.length===1")

    def test_duel_pins_both_players_and_stops_at_win(self):
        p = self.page
        self.assertEqual(p.locator("#top .profile").count(), 5)
        self.pick("bottom", 2)
        self.assertEqual(p.locator("#board .target").count(), 0)
        p.click("#top [data-sims='128']")
        p.click("#step")
        p.wait_for_function("!busy && state.moves.length===1")
        self.assertFalse(p.evaluate("running"))
        self.champion = "later"
        p.click("#rank")
        p.wait_for_selector("#notice:not(:empty)")
        p.click("#close")
        p.click("[data-speed='4']")
        p.click("#toggle")
        p.wait_for_function("state.winner===0 && !running")
        self.assertEqual(self.calls, [("second", 32), ("champ", 128)] * 4 + [("second", 32)])
        self.assertEqual(p.locator("#victory").get_attribute("data-holder"), "portrait2")
        self.assertEqual(p.locator("#victory").get_attribute("data-emblem"), "elephant")
        self.assertTrue(p.locator("#step").is_disabled())
        self.assertTrue(p.locator("#toggle").is_disabled())
        p.keyboard.press("Space")
        self.assertTrue(p.locator("#victory").is_hidden())
        self.assertEqual(p.evaluate("state.winner"), 0)
        p.click("#again")
        p.wait_for_function("!busy && state.moves.length===0")
        p.click("#step")
        p.wait_for_function("!busy && state.moves.length===1")
        p.click("#step")
        p.wait_for_function("!busy && state.moves.length===2")
        self.assertEqual(self.calls[-1], ("later", 128))

    def test_switch_side_and_undo(self):
        p = self.page
        self.pick("top", 1)
        p.click('[aria-label^="c1 "]')
        p.click('#options .direction')
        p.wait_for_function("!busy && state.moves.length===2")
        self.assertEqual(self.calls, [("first", 32)])
        p.click("#undo")
        p.wait_for_function("!busy && state.moves.length===0")
        self.pick("top", 0)
        p.wait_for_function("!busy && state.moves.length===1")
        self.assertEqual(p.locator("#bottom .camp use").get_attribute("href"), "#rhino")
        self.assertEqual(self.calls, [("first", 32)] * 2)
        self.assertEqual(p.locator("#bottom [data-sims]").count(), 0)

    def test_phone_picker_and_keyboard(self):
        p = self.page
        p.set_viewport_size(dict(width=390, height=844))
        self.pick("bottom", 3)
        p.click("#bottom .pick")
        p.keyboard.press("Escape")
        self.assertTrue(p.locator("#bottom .sheet").is_hidden())
        self.assertEqual(p.locator("#bottom .pick").get_attribute("aria-expanded"), "false")
        p.click("#bottom .pick")
        p.keyboard.press("ArrowUp")
        p.keyboard.press("Enter")
        p.wait_for_function("!busy && seats[0]===2")
        for width in (320, 375, 382, 390, 540, 851, 1024, 1280):
            p.set_viewport_size(dict(width=width, height=844))
            self.assertEqual(p.evaluate("document.documentElement.scrollWidth"), width)
            self.assertTrue(p.evaluate("""Array.from(document.querySelectorAll('.pick,.segments,.camp'))
                                       .every(el=>el.scrollWidth<=el.clientWidth+1)"""))

    def test_language_and_push_lesson_preserve_selection(self):
        p = self.page
        p.click('[aria-label^="c1 "]')
        self.assertEqual(p.locator("#language").input_value(), "en")
        self.assertEqual(p.locator("#help").text_content(), "Rules")
        for language, help_text in (("en", "Rules"), ("es", "Reglas"),
                                    ("pirate", "Code"), ("fr", "Règles")):
            with self.subTest(language=language):
                p.select_option("#language", language)
                self.assertEqual(p.locator("#help").text_content(), help_text)
                self.assertEqual(p.locator("h1 .tricorn").is_visible(), language == "pirate")
                p.click("#help")
                if not p.locator("#pushGuide").evaluate("lesson => lesson.open"):
                    p.click("#pushGuide summary")
                for direction, points in enumerate((1, 2, 1, 0)):
                    p.locator("#orient button").nth(direction).click()
                    self.assertTrue(p.locator("#verdict b").text_content().startswith(str(points)))
                    self.assertEqual(p.locator("#verdict.pass").count(), int(points == 2))
                p.click("#closeRules")
                self.assertEqual(p.locator("#options .direction").count(), 4)
                self.assertEqual(p.evaluate("state.moves"), [])
        self.assertEqual(self.calls, [])
        p.reload()
        p.wait_for_selector("#board button")
        self.assertEqual(p.locator("#language").input_value(), "fr")
        self.assertEqual(p.locator("html").get_attribute("lang"), "fr")
        self.assertEqual(p.locator("#help").text_content(), "Règles")

    def test_two_humans_win_with_an_opponents_push(self):
        p = self.page
        p.click("#top .pick")
        p.click("#top .localPlay")
        p.wait_for_function("twoPlayers() && !busy")
        # A rhino pushes a forward-facing elephant behind the rock.
        line = ["enter 2 0", "enter-push 2 0", "enter 0 0", "push 2 0",
                "rotate 0 1", "push 7 0", "rotate 0 2", "push 12 0"]

        def human(label):
            self.assertTrue(p.evaluate("m => state.legal.includes(m)", label))
            p.evaluate("m => play(m)", label)
            p.wait_for_function("!busy")

        for label in line:
            human(label)
        self.assertEqual(p.evaluate("state.winner"), 0)
        self.assertEqual(p.locator("#victory").get_attribute("data-square"), "c5")
        self.assertEqual(p.locator("#victory").get_attribute("data-emblem"), "elephant")
        self.assertEqual(p.locator("#victory").get_attribute("data-holder"), "")
        self.assertTrue(p.locator("#victory").is_visible())
        p.click("#undo")
        self.assertTrue(p.locator("#victory").is_hidden())
        self.assertEqual(p.evaluate("state.moves"), line)
        self.assertFalse(p.evaluate("busy"))
        self.assertEqual(p.locator("#board .crowned").count(), 0)
        p.click("#undo")
        p.wait_for_function("!busy && state.moves.length===7")
        p.click("#undo")
        p.wait_for_function("!busy && state.moves.length===6")
        # The same push now wins for the rhino one square further back.
        human("rotate 17 1")
        human("push 12 0")
        self.assertEqual(p.evaluate("state.winner"), 1)
        self.assertEqual(p.locator("#victory").get_attribute("data-square"), "c4")
        self.assertEqual(p.locator("#victory").get_attribute("data-emblem"), "rhino")
        p.keyboard.press("Escape")
        self.assertTrue(p.locator("#victory").is_hidden())
        p.click("#options button")
        self.assertTrue(p.locator("#victory").is_visible())
        p.click("#victory")
        self.assertTrue(p.locator("#victory").is_hidden())
        self.assertEqual(p.evaluate("state.moves"), line[:6] + ["rotate 17 1", "push 12 0"])
        self.assertEqual(self.calls, [])
        self.pick("top", 1)
        self.assertFalse(p.evaluate("twoPlayers()"))

    def win_as_human(self):
        p = self.page
        for move in ("enter 2 0", "move 2 7 0", "push 7 0", "push 12 0", "push 17 0"):
            p.evaluate("m => play(m)", move)
            p.wait_for_function("!busy && (over() || state.moves.length%2===0)")

    def test_human_victory_and_replay_use_controller(self):
        p = self.page
        p.clock.install()
        self.win_as_human()
        win = p.locator("#victory")
        self.assertEqual(win.get_attribute("data-holder"), "portrait0")
        self.assertEqual(win.get_attribute("data-square"), "c5")
        p.select_option("#language", "fr")
        self.assertIn("Victoire", win.get_attribute("aria-label"))
        # Reduced motion holds the second still until an explicit dismissal.
        p.clock.fast_forward(2000)
        p.clock.fast_forward(60000)
        self.assertTrue(win.is_visible())
        p.click("#new")
        self.assertTrue(win.is_hidden())
        self.assertTrue(p.evaluate("!busy && state.winner===0"))
        p.click("#new")
        p.wait_for_function("!busy && !state.moves.length")
        self.assertEqual(p.locator("#options button").count(), 0)

    def test_summit_keeps_moving_until_key_or_click(self):
        p = self.page
        p.clock.install()
        self.win_as_human()
        win = p.locator("#victory")
        p.keyboard.press("a")
        self.assertTrue(win.is_hidden())
        p.emulate_media(reduced_motion="no-preference")
        p.click("#replay")
        p.clock.fast_forward(120000)
        self.assertTrue(win.is_visible())
        self.assertEqual(p.locator("#board .crowned").count(), 1)
        self.assertEqual(p.locator("#replay").inner_text(), "Show final board")
        canvas = win.locator("canvas")
        first = canvas.evaluate("c => c.toDataURL()")
        p.clock.fast_forward(400)
        self.assertNotEqual(first, canvas.evaluate("c => c.toDataURL()"))
        # Replay still has focus. Enter must dismiss without starting another replay.
        p.keyboard.press("Enter")
        self.assertTrue(win.is_hidden())
        self.assertEqual(p.locator("#replay").inner_text(), "Replay victory")
        p.click("#replay")
        p.mouse.click(2, 2)
        self.assertTrue(win.is_hidden())
        self.assertEqual(p.evaluate("state.winner"), 0)
