import json
import unittest
from evercore import World, Scenario, TownSpec
from evercore.engine import TERMINAL

class WorldTests(unittest.TestCase):
    def test_repeated_seed(self):
        a,b=World(seed=19),World(seed=19)
        a.advance(1000); b.advance(1000)
        self.assertEqual(a.digest(),b.digest())
    def test_different_seed(self):
        a,b=World(seed=1),World(seed=2)
        a.advance(90); b.advance(90)
        self.assertNotEqual(a.digest(),b.digest())
    def test_snapshot_roundtrip(self):
        a=World(); a.advance(800)
        b=World.restore(json.loads(json.dumps(a.snapshot())))
        self.assertEqual(a.digest(),b.digest())
        a.advance(200); b.advance(200)
        self.assertEqual(a.digest(),b.digest())
    def test_chunk_independence(self):
        a,b=World(),World()
        a.advance(100); b.advance(30); b.advance(70)
        self.assertEqual(a.digest(),b.digest())
    def test_autonomous_patrol(self):
        w=World(); w.advance(365)
        q=next(q for q in w.quests.values() if q.kind=="patrol" and q.status=="completed")
        chain=w.explain(q.outcome)["events"]
        self.assertTrue({"road_raid","quest_opened","quest_accepted","road_secured","quest_completed"}.issubset({e["kind"] for e in chain}))
        self.assertGreater(w.agents[q.agent].gold,20)
    def test_forced_relief_causal_chain(self):
        w=World(Scenario("Two towns",(TownSpec("Dry",14,45,1500,1),TownSpec("Green",28,200,1500,20)),100,0,0))
        t=w.towns[1]
        # Inject actual scenario conditions, not a quest.
        t.drought=10; t.weather_event=w._emit("drought",1,summary="Drought struck Dry.")
        w.advance(7)
        q=next(q for q in w.quests.values() if q.kind=="relief")
        self.assertEqual(q.status,"completed")
        kinds={e["kind"] for e in w.explain(q.outcome)["events"]}
        self.assertTrue({"drought","food_shortage","food_delivered","quest_completed"}.issubset(kinds))
    def test_expiry_refunds_escrow(self):
        w=World(Scenario("Quiet",(TownSpec("A",7,100),TownSpec("B",7,100)),50,0,0))
        t=w.towns[1]; t.threat=50; t.threat_event=w._emit("road_raid",1,summary="Raid")
        for a in w.agents.values(): a.role="artisan"
        balance=t.treasury
        w._issue("patrol",t,t.threat_event)
        self.assertEqual(t.treasury,balance-20)
        # Tick the quest scheduler manually to isolate expiry from retry rules.
        w.day=11; w._quest_tick(w._residents())
        q=w.quests[1]
        self.assertEqual(q.status,"expired"); self.assertEqual(t.treasury,balance)
    def test_duplicate_quest_prevented(self):
        w=World(); t=w.towns[1]; cause=w._emit("road_raid",1,summary="Raid")
        w._issue("patrol",t,cause); balance=t.treasury
        w._issue("patrol",t,cause)
        self.assertEqual(len(w.quests),1); self.assertEqual(t.treasury,balance)
    def test_generation_and_memory_caps(self):
        s=Scenario("Generations",(TownSpec("A",15,150),TownSpec("B",15,150)),60,10,10,30)
        w=World(s); w.advance(1500)
        self.assertTrue(any(e.kind=="birth" for e in w.events))
        self.assertTrue(any(e.kind=="death" for e in w.events))
        self.assertLessEqual(w.summary()["population"],60)
        for a in w.agents.values():
            self.assertLessEqual(len(a.memory),16); self.assertLessEqual(len(a.relations),12)
        self.assertEqual(World.restore(w.snapshot()).digest(),w.digest())
    def test_invariants_multi_seed(self):
        for seed in range(8):
            w=World(seed=seed); w.advance(730)
            self.assertEqual(World.restore(w.snapshot()).digest(),w.digest())
            for e in w.events:
                self.assertTrue(all(c<e.id for c in e.causes))
            self.assertTrue(all(q.outcome for q in w.quests.values() if q.status in TERMINAL))
            self.assertTrue(all(t.food>=0 and t.treasury>=0 for t in w.towns.values()))
    def test_validated_host_intervention(self):
        w=World(); a,b=w.towns[1],w.towns[2]; total=a.food+b.food
        eid=w.transfer_food(1,2,10)
        self.assertEqual(a.food+b.food,total)
        self.assertEqual(w.events[eid-1].kind,"host_food_transfer")
        old=w.digest()
        with self.assertRaises(ValueError): w.transfer_food(1,2,10000)
        self.assertEqual(old,w.digest())
    def test_bad_days(self):
        w=World()
        for d in (-1, True, 36501, "4"):
            with self.assertRaises(ValueError): w.advance(d)
        self.assertEqual(w.day,0)
    def test_reject_corrupt_refs(self):
        w=World(); w.advance(365); s=w.snapshot()
        s["events"][-1]["causes"]=[s["events"][-1]["id"]]
        with self.assertRaises(ValueError): World.restore(s)
    def test_reject_invalid_population(self):
        with self.assertRaises(ValueError): Scenario("A",(TownSpec("A",10),TownSpec("A",10)))
    def test_no_world_mutation_on_explain(self):
        w=World(); w.advance(365); old=w.digest()
        w.chronicle(3); w.explain(len(w.events))
        self.assertEqual(old,w.digest())
