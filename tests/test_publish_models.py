import hashlib
import unittest
from unittest.mock import Mock, patch

from siam.checkpoints import publish as pm


def uploaded(name, data):
    return dict(name=name, state="uploaded", size=len(data),
                digest="sha256:" + hashlib.sha256(data).hexdigest())


class ReleaseTests(unittest.TestCase):
    def test_select_titles_and_elo_without_duplicates(self):
        rows = [dict(key="a", champion="a", iteration=1),
                dict(key="b", champion="b", iteration=2, engine="solver-v3"),
                dict(key="c", champion="c", iteration=3, engine="solver-v3"),
                dict(key="d", champion="c", iteration=4, engine="solver-v3")]
        cups = [dict(stage=4, standings=[dict(step=2, points=275)])]
        self.assertEqual(pm.selection(rows, cups), [(rows[2], "Reigning champion")])
        with patch.object(pm.arena, "leaderboard", return_value={
                k: dict(elo=v) for k, v in zip("abcd", (1000, 1150, 1200, 1205))}):
            models = pm.selection(rows, cups, True)
        self.assertEqual([r["key"] for r, _ in models], ["c", "d", "b"])
        self.assertIn("Highest Elo at release", models[1][1])
        self.assertIn("Tournament 4", models[2][1])
        self.assertIn("Former champion", models[2][1])

    def test_release_notes_include_the_model_and_the_match_in_english(self):
        raw = b"checkpoint"
        key = hashlib.sha256(raw).hexdigest()
        rows = [dict(key="first", iteration=1),
                dict(key=key, iteration=2, champion=key, engine="solver-v3",
                     against="first", wins=38, draws=2, losses=24, sims=96)]
        with (patch.object(pm.arena, "STORE") as store,
              patch.object(pm.arena, "decode", return_value=(None, 2))):
            store.__truediv__.return_value.read_bytes.return_value = raw
            info, files = pm.prepare(rows, [])
        self.assertIn("Download **siam-2.pt**", info["body"])
        self.assertIn("python play.py --model siam-2.pt", info["body"])
        self.assertIn("model 1 at 96 simulations per move (38 W, 2 D, 24 L)", info["body"])
        self.assertIn("| `siam-2.pt` | Reigning champion |", info["body"])
        self.assertEqual(files["siam-2.pt"], raw)

    def setUp(self):
        self.enterContext(patch.object(pm, "print", create=True))
        self.api = Mock()
        self.repo = dict(full_name=pm.REPO, private=True, default_branch="main")
        self.info = dict(tag_name="champion-2", name="Siam · Champion 2", body="notes")
        self.files = {"siam-2.pt": b"model", "SHA256SUMS": b"sums"}
        self.release = dict(self.info, id=1, draft=True, assets=[], html_url="example")

    def test_retries_only_missing_assets_then_publishes(self):
        self.release["assets"].append(uploaded("siam-2.pt", b"model"))
        self.api.request.side_effect = [
            self.repo, [self.release], uploaded("SHA256SUMS", b"sums"),
            dict(self.release, draft=False)]
        self.assertEqual(pm.publish(self.api, self.info, self.files), "example")
        self.assertEqual([c.args[0] for c in self.api.request.call_args_list],
                         ["GET", "GET", "POST", "PATCH"])

    def test_conflict_never_publishes(self):
        self.release["assets"].append(uploaded("siam-2.pt", b"other"))
        self.api.request.side_effect = [self.repo, [self.release]]
        with self.assertRaises(ValueError):
            pm.publish(self.api, self.info, self.files)
        self.assertEqual(self.api.request.call_count, 2)

    def test_repeated_publication_is_read_only(self):
        assets = [uploaded(name, data) for name, data in self.files.items()]
        self.api.request.side_effect = [self.repo, [dict(self.release, draft=False, assets=assets)]]
        self.assertEqual(pm.publish(self.api, self.info, self.files), "example")
        self.assertEqual(self.api.request.call_count, 2)

    def test_public_repository_is_rejected(self):
        self.api.request.return_value = dict(self.repo, private=False)
        with self.assertRaises(ValueError):
            pm.publish(self.api, self.info, self.files)
        self.assertEqual(self.api.request.call_count, 1)

    def test_watch_handles_skipped_polls_and_retries_in_order(self):
        def event(k, champion):
            return dict(key=k, champion=champion, engine="solver-v3")

        old = [event("a", "a"), event("b", "b"), event("c", "b")]
        newer = old + [event("d", "d"), event("e", "d"), event("f", "f")]
        process = Mock()
        process.is_running.side_effect = [True, True, False]
        with (patch.object(pm.arena, "history", side_effect=[old, newer, newer]),
              patch.object(pm.time, "sleep"), patch.object(pm, "GitHub"),
              patch.object(pm, "prepare", return_value=(self.info, self.files)) as prepare,
              patch.object(pm, "publish", side_effect=["ok", TimeoutError(), "ok", "ok"])):
            pm.watch(process)
        self.assertEqual([c.args[0][-1]["key"] for c in prepare.call_args_list], ["b", "d", "d", "f"])
