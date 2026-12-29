"""Long-run village activity, spatial dispersion, and inventory accounting."""
from collections import Counter
import unittest

from evercore.genesis import GenesisWorld
from evercore.genesis_planner import farming


def total_grain(world):
    return sum(e["attrs"].get("grain",0) for e in world.entities.values())


class FarmingRoutineTests(unittest.TestCase):
    def test_village_life_and_no_market_pile_up(self):
        pack=farming()
        for seed in (42,43,44):
            with self.subTest(seed=seed):
                w=GenesisWorld(pack,seed)
                self.assertEqual(w.summary()["counts"],
                    {"farmer":20,"field":12,"market":4,"resident":8,"home":4})
                farmers={e["id"] for e in w.entities.values() if e["type"]=="farmer"}
                harvesters=set();deliverers=set();movers=set();activity=Counter()
                for day in range(1,46):
                    before={e["id"]:(e["x"],e["y"]) for e in w.entities.values() if e["type"]=="farmer"}
                    stock=total_grain(w)
                    w.advance()
                    activity.update(w.last_activity["state_changes"])
                    # All transfers conserve their actual grain; only authored
                    # crop growth, consumption and outside sales change totals.
                    net=0
                    for event in w.events:
                        if event["day"]!=day:continue
                        change=sum((c["after"] or {}).get("attrs",{}).get("grain",0)-
                                   (c["before"] or {}).get("attrs",{}).get("grain",0) for c in event["changes"])
                        if event["rule"] in ("harvest","market_drop","resident_shop"):self.assertEqual(change,0)
                        if change:self.assertIn(event["rule"],("ripen","eat","resident_eat","market_export"))
                        net+=change
                        if event["rule"]=="harvest":harvesters.add(event["actor"])
                        if event["rule"]=="market_drop":deliverers.add(event["actor"])
                    self.assertEqual(total_grain(w),stock+net)
                    positions=Counter((e["x"],e["y"]) for e in w.entities.values() if e["type"]=="farmer")
                    for e in w.entities.values():
                        if e["id"] in farmers and before[e["id"]]!=(e["x"],e["y"]):movers.add(e["id"])
                    # Regression for the old 18–19/20 market pile-up.
                    if day>=16:
                        self.assertLessEqual(max(positions.values()),5)
                        self.assertGreaterEqual(len(positions),10)
                self.assertEqual(harvesters,farmers)
                self.assertEqual(deliverers,farmers)
                self.assertEqual(movers,farmers)
                for key in ("market_drop","resident_shop","rest","resident_home","ripen"):
                    self.assertGreater(activity[key],0)
                self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())

    def test_old_saved_mechanics_are_not_replaced(self):
        p=farming()
        # A saved custom pack retains its own rules/initial settings, even
        # after the library example changes.
        p["name"]="My private village"
        p["rules"]=[rule for rule in p["rules"] if rule["id"]!="market_export"]
        w=GenesisWorld(p,42);w.advance(2)
        restored=GenesisWorld.restore(w.snapshot())
        self.assertEqual(restored.spec,p)
        w.advance();restored.advance()
        self.assertEqual(w.digest(),restored.digest())
