"""Scenario-agnostic crowd telemetry and opt-in bounded deterministic movement."""
import copy
import unittest
from collections import Counter

from evercore.genesis import GenesisWorld, validate
from evercore.genesis_architect import verify_contract, validate_contract
from evercore.genesis_lab import lab
from evercore.genesis_planner import entity, group, rule, effect, attr, trial


def scenario(kind="courier", disperse=False):
    return {"schema":1,"name":"Gathering test","width":8,"height":8,"capacity":32,
            "types":[entity(kind,"Mobile",attr("activity")),entity("crate","Crate")],
            "groups":[group(kind,8,3,3),group("crate",8,3,3)],
            "rules":[rule("move","Movement",kind,[effect("disperse" if disperse else "wander")],
                          chance=1000 if disperse else 0,priority=20),
                     rule("work","Work",kind,[effect("add","activity",1)],priority=10)]}


class CrowdingTests(unittest.TestCase):
    def test_arbitrary_mobile_types_warn_but_static_objects_do_not(self):
        for kind in ("courier","robot","zombie"):
            with self.subTest(kind=kind):
                pack=scenario(kind)
                report=lab(pack,42,2,4)
                self.assertEqual(report["summary"]["crowding_alerts"],[
                    {"type":kind,"seeds":[42,43],"peak_same_cell":8}])
                self.assertEqual(report["runs"][0]["crowding"][kind]["first_sustained_day"],2)
                self.assertFalse(report["runs"][0]["crowding"]["crate"]["mobile"])
                self.assertIsNone(report["runs"][0]["crowding"]["crate"]["first_sustained_day"])
                self.assertEqual(trial(pack,42,4)["crowding_alerts"][0]["type"],kind)
                self.assertEqual(GenesisWorld(pack).summary()["population"],16)

    def test_disperse_relaxes_crowd_and_replays_without_changing_population(self):
        pack=scenario("robot",True)
        for seed in (42,43,44):
            w=GenesisWorld(pack,seed);other=GenesisWorld.restore(w.snapshot())
            for _ in range(5):
                w.advance();other.advance()
            counts=Counter((e["x"],e["y"]) for e in w.entities.values() if e["type"]=="robot")
            self.assertEqual(max(counts.values()),1)
            self.assertEqual(sum(counts.values()),8)
            self.assertEqual(w.digest(),other.digest())
            self.assertTrue(all(0<=x<8 and 0<=y<8 for x,y in counts))
        self.assertEqual(lab(pack,42,3,5)["summary"]["crowding_alerts"],[])
        single=copy.deepcopy(pack);single["groups"][0]["count"]=1
        w=GenesisWorld(single);w.advance(3)
        self.assertEqual((w.entities[1]["x"],w.entities[1]["y"]),(3,3))

    def test_dispersal_work_and_actor_only_validation(self):
        pack=scenario("robot",True)
        pack["rules"][0]["target"]="crate"
        pack["rules"][0]["effects"][0]["side"]="target"
        with self.assertRaises(ValueError):validate(pack)
        pack=scenario("robot",True);pack["capacity"]=1024
        pack["rules"][0]["effects"]=[effect("disperse")]*4
        with self.assertRaisesRegex(ValueError,"work budget"):validate(pack)

    def test_explicit_spatial_contract_checks_initial_and_later_samples(self):
        check={"id":"spread","description":"At most 2 robots per tile","kind":"max_same_cell",
               "actor":"robot","target":"","op":"","side":"","attribute":"","result_type":"","value":2}
        contract={"checks":[check],"unsupported":[]}
        self.assertFalse(verify_contract(scenario("robot",True),contract)["passed"])
        pack=scenario("robot");pack["groups"]=[group("robot",1,i,1) for i in range(8)]+[group("crate",8,3,3)]
        self.assertTrue(verify_contract(pack,contract)["passed"])
        check["value"]=0
        with self.assertRaises(ValueError):validate_contract(contract)

    def test_no_sustained_warning_for_short_contact(self):
        pack=scenario("robot",True)
        result=trial(pack,42,5)
        self.assertEqual(result["crowding"]["robot"]["peak_same_cell"],8)
        self.assertLess(result["crowding"]["robot"]["max_streak"],3)
        self.assertEqual(result["crowding_alerts"],[])
