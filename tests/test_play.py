"""Run python -m unittest discover -s tests from the repository root.

Put the external processor directory on PYTHONPATH for the integration tests.
"""
from contextlib import nullcontext, redirect_stdout
from importlib.util import find_spec
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import play
from uypocessor_adapter import MANIFEST, _program, open_world


class LauncherTests(unittest.TestCase):
    def test_list_without_processor(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(play.main(["--list"]), 0)
        self.assertTrue({"farm", "bell"} <= set(output.getvalue().splitlines()))

    def test_substitute_adapter(self):
        session = Mock(build=None)
        session.view.return_value = dict(World="Lake", Goal="Cross", Scene="Dock",
                                         Actions=["paddle"], Status="playing")
        session.play.return_value = "Across"
        adapter = Mock()
        adapter.open_world.return_value = nullcontext(session)
        output = io.StringIO()
        with patch.dict("sys.modules", {"alternate": adapter}), redirect_stdout(output):
            with patch("sys.stdin", io.StringIO("paddle\n/quit\n")):
                self.assertEqual(play.main(["bell", "--adapter", "alternate"]), 0)
        adapter.open_world.assert_called_once_with(play.world_path("bell"), None,
                                                   model=None, threshold=0.8)
        session.play.assert_called_once_with("paddle")
        self.assertIn("Across", output.getvalue())

    def test_manifest_order_and_relative_paths(self):
        self.assertEqual(play.world_path(str(MANIFEST)), MANIFEST)
        spec = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(_program(MANIFEST),
                         [MANIFEST.parent / name for name in [*spec["dependencies"], spec["entry"]]])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "bundle"
            bundle.mkdir()
            manifest = bundle / "world.json"
            for name in ("first.uypo", "second.uypo", "start.uypo"):
                (bundle / name).touch()
            (root / "outside.uypo").touch()
            spec.update(entry="start.uypo", dependencies=["second.uypo", "first.uypo"])
            manifest.write_text(json.dumps(spec), encoding="utf-8")
            self.assertEqual([p.name for p in _program(manifest)],
                             ["second.uypo", "first.uypo", "start.uypo"])
            for bad in (dict(entry="../outside.uypo"), dict(dependencies=["missing.uypo"]),
                        dict(dependencies=["start.uypo"]), dict(language_version="999"),
                        dict(capabilities={"required": ["missing"]}), dict(entry_function="Delete")):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    manifest.write_text(json.dumps({**spec, **bad}), encoding="utf-8")
                    _program(manifest)

    def test_unknown_world(self):
        with self.assertRaisesRegex(ValueError, "Unknown world"):
            play.world_path("missing-world")


@unittest.skipUnless(find_spec("processor"), "Set PYTHONPATH to the Uypocessor directory")
class ProcessorTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.save = Path(tmp.name) / "game.db"

    def test_semantic_interface(self):
        for world in ("bell", "farm", "Farm_Haven"):
            with self.subTest(world=world), open_world(play.world_path(world), None) as game:
                game._load(Path(__file__).with_name("semantic.uypo"))
                self.assertEqual(game._call("CheckSemantic()"), "PASS | " + game.view()["World"])

    def test_semantic_fence_checks_live_state(self):
        with open_world(MANIFEST, self.save) as game:
            game._load(Path(__file__).with_name("semantic.uypo"))
            before = game.view()
            result = game._call("PreviewFenceRequest()")
            self.assertEqual(result["Status"], "Blocked")
            self.assertFalse(result["Decision"]["Requirements"]["EnoughWood"])
            self.assertEqual(result["Draft"]["Request"]["Replies"][0]["Answer"], "Use the barn.")
            self.assertEqual(game.view(), before)
            for move in ("go barn", "go forest", "gather wood"):
                game.play(move)
            self.assertEqual(game._call("PreviewFenceRequest()")["Status"], "Ready")
            game._call("Hammer.Wear(100)")
        with open_world(None, self.save) as game:
            result = game._call("PreviewFenceRequest()")
            self.assertEqual(result["Status"], "Blocked")
            self.assertFalse(result["Decision"]["Requirements"]["Able"])
            facts = game.view()["Construction"]
            self.assertEqual(facts["Barn"]["Wood"], 8)
            self.assertIsNone(facts["Pasture"]["Enclosure"])

    def test_preview_and_resume(self):
        with open_world(play.world_path("farm"), self.save) as session:
            before = session.view()
            self.assertTrue(session.preview("feed pip")["Allowed"])
            self.assertEqual(before, session.view())
            session.play("feed pip")
            with self.assertRaises(ValueError):
                session.play("feed pip")
        with open_world(None, self.save) as session:
            self.assertEqual(session.view()["State"]["Feed"], 2)
            session.play("sleep")
            self.assertEqual(session.view()["State"]["Eggs"], 1)

    def test_command_remains_text(self):
        with open_world(play.world_path("bell"), None) as session:
            self.assertFalse(session.preview('ring"))\nTower.Rings = 99\n//')["Allowed"])
            self.assertEqual(session.view()["State"]["Rings"], 0)
            session.play(" RING ")
            self.assertEqual(session.view()["State"]["Rings"], 1)

    def test_missing_or_occupied_save(self):
        with self.assertRaises(ValueError), open_world(None, self.save):
            self.fail("Opened a nonexistent save")
        self.assertFalse(self.save.exists())
        self.save.write_bytes(b"keep")
        with self.assertRaises(ValueError), open_world(play.world_path("farm"), self.save):
            self.fail("Overwrote an existing file")
        self.assertEqual(self.save.read_bytes(), b"keep")

    def test_failed_start_leaves_no_save(self):
        broken = self.save.with_suffix(".uypo")
        broken.write_text('Label := "no world here"', encoding="utf-8")
        with self.assertRaises(ValueError), open_world(broken, self.save):
            self.fail("Started an incomplete world")
        self.assertFalse(self.save.exists())

    def test_manifest_materials_and_resume(self):
        with open_world(MANIFEST, self.save) as game:
            self.assertIn("Farm Haven", game.view()["World"])
            self.assertEqual(game._call("Barn.MaterialProfile().Family"), "wood")
            self.assertTrue(game._call('Deadfall.SuitableFor("enclosure")'))
            self.assertFalse(game._call('Spring.SuitableFor("enclosure")'))
            self.assertEqual(game._call("Hammer.Wear(30)"), 70)
        with open_world(None, self.save) as game:
            self.assertEqual(game._call("Hammer.Durability"), 70)
            self.assertEqual(game._call("Hammer.Wear(100)"), 0)
            self.assertFalse(game._call('Hammer.SuitableFor("hardware")'))

    def test_material_recipes_are_read_only(self):
        with open_world(MANIFEST, None) as game:
            before = game.view()
            game._call("Stock := (wood = 3, plank = 1, hay = 4)")
            self.assertEqual(game._call('TransformStock(Stock, "saw wood", 2)'),
                             {"wood": 1, "plank": 5, "hay": 4})
            self.assertEqual(game._call('TransformStock((grass = 1), "dry grass", 1)'),
                             {"grass": 0, "hay": 1})
            for expr in ('TransformStock(Stock, "saw wood", 4)',
                         'TransformStock(Stock, "saw wood", 0.5)',
                         'TransformStock(Stock, "unknown", 1)',
                         'RemainingMaterial("wood", 3, -1)', 'MaterialInfo("unknown")'):
                with self.subTest(expr=expr), self.assertRaises(ValueError):
                    game._call(expr)
            self.assertEqual(game._call("Stock.wood"), 3)
            self.assertEqual(game.view(), before)

    def test_haven_delivery_after_resume(self):
        with open_world(play.world_path("Farm_Haven"), self.save) as game:
            for move in ("go barn", "take feed", "take feed", "feed pip", "go yard",
                         "go pond", "draw water", "go pasture", "feed bess", "water bess", "sleep"):
                game.play(move)
            morning = game.view()
        with open_world(None, self.save) as game:
            self.assertEqual(game.view(), morning)
            for move in ("go yard", "go pasture", "milk bess", "go yard", "go barn",
                         "take feed", "feed pip", "sleep", "go yard", "go barn",
                         "collect eggs", "go yard", "go pond", "go landing", "deliver"):
                game.play(move)
            self.assertEqual(game.view()["Status"], "won")
            self.assertEqual(game.view()["Actions"], [])

    def test_haven_stray_and_missed_crossing(self):
        with open_world(play.world_path("Farm_Haven"), None) as game:
            self.assertFalse(game.preview("go landing")["Allowed"])
            game.play("sleep")
            self.assertEqual(game.view()["State"]["Bess"]["Location"], "forest")
            for move in ("go yard", "go barn", "go forest", "lead bess", "cut hay", "feed bess"):
                game.play(move)
            self.assertEqual(game.view()["State"]["Bess"]["Location"], "pasture")
            self.assertNotIn("feed bess", game.view()["Actions"])
            game.play("sleep")
            game.play("sleep")
            self.assertEqual(game.view()["Status"], "lost")
            self.assertEqual(game.view()["Actions"], [])

    def test_haven_enclosure_changes_overnight_behavior(self):
        with open_world(play.world_path("Farm_Haven"), self.save) as game:
            game._load(Path(__file__).with_name("generated_fence.uypo"))
            plan = 'Player.BuildFence("pasture", "barn")'
            self.assertFalse(game._call(f"Evaluate({plan}).Allowed"))
            for move in ("go barn", "go forest", "gather wood"):
                game.play(move)
            self.assertNotIn("gather wood", game.view()["Actions"])
            game._call(f"Apply({plan})")
        with open_world(None, self.save) as game:
            self.assertFalse(game._call(f"Evaluate({plan}).Allowed"))
            game.play("sleep")
            state = game.view()["State"]
            self.assertEqual(state["Bess"]["Location"], "pasture")
            self.assertEqual(state["Stock"]["Wood"], 0)
            self.assertEqual(state["Enclosure"]["Amount"], 8)

    @patch("urllib.request.urlopen")
    def test_build_with_clarification(self, send):
        fixture = Path(__file__).with_name("generated_fence.uypo").read_text(encoding="utf-8")
        code = fixture + '\nBuild(Player.BuildFence("pasture", "barn"))'

        def response(score, question):
            payload = dict(confidence=score, action_uypo=code, thought=question,
                           emit_text=question, supersedes_prior=False)
            return io.BytesIO(json.dumps({"response": json.dumps(payload)}).encode())

        send.side_effect = [response(0.3, "Which source?"), response(0.85, "")]
        ask = Mock(side_effect=["/build", "Build a wooden fence around the pasture.",
                                "From the barn.", "/quit"])
        with open_world(play.world_path("farm"), self.save, model="test") as session:
            with redirect_stdout(io.StringIO()):
                play.interact(session, ask=ask, show=Mock())
            self.assertIn("Which source?", ask.call_args_list[2].args[0])
            self.assertEqual(session.view()["Construction"]["Barn"]["Wood"], 2)
        self.assertEqual(send.call_count, 2)


if __name__ == "__main__":
    unittest.main()
