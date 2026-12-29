"""Dependency-free generation, generic mechanics, safe failure and Studio UX."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from evercore.genesis import GenesisWorld, canonical
from evercore.genesis_native import compile_native, NativePromptError
from evercore.genesis_planner import plan
from evercore.genesis_lab import lab
from evercore.genesis_studio import GenesisStudio

CUSTOM = """World: Ink workshop
Map: 12x12
Capacity: 12
Type: ink_maker | Ink maker | ink=20[0..20]
Type: scribe | Scribe | ink=0[0..20]
Type: archive | Archive | ink=0[0..20]
Place: 1 ink_maker at 5,5
Place: 1 scribe at 5,5
Place: 1 archive at 5,5
Rule: scribe near ink_maker within 0 | take 4 ink | priority 90
Rule: scribe near archive within 0 | give 2 ink | priority 80
"""


class NativeTests(unittest.TestCase):
    def test_novel_resource_and_no_model(self):
        with patch("evercore.genesis_planner.OllamaPlanner", side_effect=AssertionError("Must not call model")):
            result = plan(CUSTOM, backend="native", seed=42)
        self.assertEqual(result["backend"],"native")
        self.assertEqual(result["source"], CUSTOM.strip())
        self.assertTrue(result["trial"]["exact_replay"])
        self.assertEqual(result["trial"]["state_changes"], {"rule_01":5,"rule_02":5})
        world=GenesisWorld(result["pack"])
        for _ in range(10):
            world.advance()
            self.assertEqual(sum(e["attrs"]["ink"] for e in world.entities.values()),20)
        self.assertEqual(world.entities[3]["attrs"]["ink"],20)
        self.assertEqual(world.digest(),GenesisWorld.restore(world.snapshot()).digest())

    def test_starters_editable_and_multiseed(self):
        for name in ("World War VI","Zombie outbreak","Farming village","Crystal workshop"):
            with self.subTest(name=name), patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Network/model")):
                result=plan(name,backend="native")
                pack,source,expanded=compile_native(result["source"])
                self.assertFalse(expanded)
                self.assertEqual(pack,result["pack"])
                self.assertTrue(result["trial"]["exact_replay"])
                self.assertTrue(result["trial"]["state_changes"])
                report=lab(pack,42,3,20)
                self.assertTrue(report["exact_replay"])
                self.assertFalse(report["summary"]["no_state_change_seeds"])
                if name=="World War VI":
                    self.assertTrue(all(r["final_counts"].get("refugee",0)>0 for r in report["runs"]))
                if name=="Zombie outbreak":
                    self.assertTrue(all(r["final_counts"].get("zombie",0)>4 for r in report["runs"]))

    def test_new_types_conversion_and_conditions(self):
        source="""World: New machine world
Map: 8x8
Capacity: 16
Type: spark | Spark | charge=1[0..2]
Type: automaton | Automaton | charge=0[0..2]
Type: active_machine | Active machine
Place: 1 spark at 2,2
Place: 1 automaton at 2,2
Rule: automaton near spark within 0 | take 1 charge | priority 90 | when target.charge > 0
Rule: automaton | become active_machine | priority 80 | when actor.charge >= 1
Rule: active_machine | disperse | priority 40
"""
        pack,_,_=compile_native(source)
        world=GenesisWorld(pack);world.advance()
        self.assertEqual(world.summary()["counts"].get("active_machine"),1)

    def test_unknown_instruction_not_ignored(self):
        for source in ("Create a war with arbitrary unsupported mechanics",
                       "World War VI with a new unsupported mechanic",
                       CUSTOM+"Unknown: something\n",
                       CUSTOM.replace("give 2 ink","execute shell command"),
                       CUSTOM.replace("give 2 ink","give 2 ink | when actor.ink ~~ 0")):
            with self.subTest(source=source),self.assertRaisesRegex(NativePromptError,"Line"):
                compile_native(source)

    def test_validation_and_bounds(self):
        for source in (CUSTOM.replace("Capacity: 12","Capacity: 2"),
                       CUSTOM.replace("within 0","within 99"),
                       CUSTOM.replace("ink=20[0..20]","ink=21[0..20]"),
                       CUSTOM.replace("take 4 ink","take 0 ink"),
                       CUSTOM.replace("ink_maker within 0","missing within 0"),
                       CUSTOM.replace("priority 90","priority 99 | priority 80"),
                       CUSTOM.replace("12x12","9999x9999"),
                       CUSTOM.replace("Capacity: 12","Capacity: 1024")+"Rule: scribe near ink_maker within 0 | take 1 ink\nRule: scribe near archive within 0 | give 1 ink\n",
                       CUSTOM+"World: duplicate\n", "x"*8001):
            with self.subTest(source=source[:70]),self.assertRaises(NativePromptError):
                compile_native(source)
        valid=compile_native(CUSTOM)[0]
        self.assertEqual(canonical(valid),canonical(compile_native(CUSTOM)[0]))

    def test_studio_without_model_and_safe_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            studio=GenesisStudio(Path(directory)/"native.db")
            def generate(prompt):
                studio.dispatch({"op":"generate","prompt":prompt,"backend":"native","model":"not-installed","seed":42})
                deadline=time.monotonic()+5
                while studio.state()["job"]["status"]=="pending" and time.monotonic()<deadline:
                    time.sleep(.01)
                return studio.state()["job"]
            with patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Must not call Ollama")):
                ready=generate("World War VI")
                self.assertEqual(ready["status"],"ready")
                self.assertEqual(ready["result"]["backend"],"native")
                failure=generate("Unsupported private text must not echo")
                self.assertEqual(failure["status"],"error")
                self.assertIn("Line 1:",failure["error"])
                self.assertNotIn("private text",failure["error"])
                self.assertIsNone(studio.world)

if __name__=="__main__":
    unittest.main()
