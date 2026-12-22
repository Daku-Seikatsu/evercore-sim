from dataclasses import replace
import unittest

from evercore import World, Scenario, Systems, Resource, Objective


class ObjectiveExtensionTests(unittest.TestCase):
    def world(self, objectives):
        return World(replace(Scenario.demo(), systems=Systems(
            (Resource("ore", "Ore", 10, 100),), objectives=tuple(objectives))))

    def test_scope_and_comparisons(self):
        w = self.world((
            Objective("total", "Total", "ore", 30),
            Objective("ceiling", "Ceiling", "ore", 30, comparison="at_most"),
            Objective("every_min", "Every min", "ore", 10, -1),
            Objective("every_max", "Every max", "ore", 10, -1, "at_most"),
            Objective("local_max", "Local max", "ore", 9, 1, "at_most"),
        ))
        w.transfer_resource(1, 2, "ore", 1)
        w.advance(1)
        self.assertEqual(set(w.systems.completed), {"total", "ceiling", "local_max"})
        w.transfer_resource(2, 1, "ore", 1)
        w.advance(1)
        self.assertEqual(set(w.systems.completed), {"total", "ceiling", "local_max", "every_min", "every_max"})
        previous = dict(w.systems.completed)
        restored = World.restore(w.snapshot())
        w.advance(3)
        restored.advance(3)
        self.assertEqual(w.systems.completed, previous)
        self.assertEqual(w.digest(), restored.digest())

    def test_defaults_preserve_old_canonical_format(self):
        w = self.world((Objective("goal", "Goal", "ore", 30),))
        raw = w.snapshot()
        definition = raw["scenario"]["systems"]["objectives"][0]
        self.assertNotIn("comparison", definition)
        self.assertEqual(World.restore(raw).digest(), w.digest())
        definition["comparison"] = "at_least"
        self.assertEqual(World.restore(raw).digest(), w.digest())

    def test_authoring_validation(self):
        for kwargs in ({"comparison": "invalid"}, {"town": -2}, {"town": True},
                       {"threshold": 0}, {"threshold": -1, "comparison": "at_most"}):
            fields = {"key": "goal", "title": "Goal", "resource": "ore", "threshold": 10}
            fields.update(kwargs)
            with self.assertRaises(ValueError):
                Objective(**fields)
        objective = Objective("zero", "Zero", "ore", 0, -1, "at_most")
        w = self.world((objective,))
        self.assertEqual(w.scenario.to_dict()["systems"]["objectives"][0]["comparison"], "at_most")
        w.advance(1)
        self.assertNotIn("zero", w.systems.completed)
