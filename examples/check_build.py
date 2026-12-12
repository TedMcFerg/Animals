"""Run with the current Python processor on PYTHONPATH. No model needed."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from build import ROOT, UypoProcessor, evaluate, run

SOURCE = (ROOT / "tests/generated_fence.uypo").read_text(encoding="utf-8")
DRAFT = SOURCE + '\nBuild(Player.BuildFence("pasture", "barn"))'


def response(score, code=DRAFT, question=""):
    data = dict(confidence=score, action_uypo=code, thought=question,
                emit_text=question, supersedes_prior=False)
    return io.BytesIO(json.dumps({"response": json.dumps(data)}).encode())


class BuildDemo(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name) / "game.db")
        self.engine = UypoProcessor(self.path, passive_sweep=False,
                                   confirm_proposals=True, confidence_threshold=0.8)
        self.addCleanup(self.engine.db.conn.close)
        self.engine.load_path(str(ROOT / "worlds/farm.uypo"))
        for out in self.engine.drain():
            self.assertEqual(out["status"], "Done")

    @patch("urllib.request.urlopen")
    def test_clarify_then_build(self, send):
        send.side_effect = [response(0.4, question="Where should the wood come from?"),
                            response(0.8)]

        def ask(prompt):
            if "Productive_Stall" not in prompt:
                return "Build a wooden fence around the pasture."
            self.assertIn("Where should the wood come from?", prompt)
            db = self.engine.db
            self.assertEqual(len(db.list_epistemic("Productive_Stall", "Persistent")), 1)
            # Look directly at the saved state. A new CLI query would interrupt clarification.
            farm = db.get_binding("Haven")[1]
            yard = json.loads(db.get_instance(farm["instance_id"])["payload_json"])["Yard"]
            self.assertEqual(yard["Barn"]["Wood"], 10)
            self.assertIsNone(yard["Pasture"]["Enclosure"])
            self.assertFalse(any("Relation Farmer.BuildFence" in s for s in db.all_registry_sources()))
            return "From the barn."

        self.assertIn("remaining: 2", run(self.engine, ask))
        prompt = json.loads(send.call_args.args[0].data)["prompt"]
        self.assertIn("wooden fence around the pasture", prompt)
        self.assertIn("From the barn.", prompt)
        self.assertEqual(len(self.engine.db.list_epistemic("Productive_Stall", "Resolved")), 1)
        self.engine.db.conn.close()
        reopened = UypoProcessor(self.path, passive_sweep=False, ollama_model=None)
        self.addCleanup(reopened.db.conn.close)
        self.assertEqual(evaluate(reopened, "Construction().Barn.Wood"), 2)
        self.assertEqual(evaluate(reopened, 'Player.BuildFence("pasture", "barn").Site'), "pasture")

    @patch("urllib.request.urlopen")
    def test_reject_extra_write_and_blocked_build(self, send):
        send.side_effect = [response(0.99, DRAFT + "\nHaven.Feed = 900"), response(0.95)]
        for reason in ["Expected one read-only", "Able"]:
            if reason == "Able":
                evaluate(self.engine, "Player.CanBuild = False")
            before = evaluate(self.engine, "Perceive()")
            with self.assertRaisesRegex(ValueError, reason):
                run(self.engine, lambda _: "Build a fence around the pasture using barn wood.")
            self.assertEqual(evaluate(self.engine, "Perceive()"), before)
            self.assertFalse(any("Relation Farmer.BuildFence" in s for s in self.engine.db.all_registry_sources()))


if __name__ == "__main__":
    unittest.main()
