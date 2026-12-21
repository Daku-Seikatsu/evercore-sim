from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from evercore import World,Scenario,WorldStore
from evercore.studio import Studio
from evercore.society import AMBITIONS

def society(spatial=True,trade=True):
    return World(replace(Scenario.demo(),society_enabled=True,spatial_enabled=spatial,trade_enabled=trade),42)

class SocietyTests(unittest.TestCase):
    def test_households_birth_and_causal_links(self):
        w=society();w.advance(365)
        s=w.society
        self.assertGreater(len(s.households),0)
        self.assertEqual(len(s.by_member),2*len(s.households))
        births=[e for e in w.events if e.kind=="birth"]
        self.assertTrue(births)
        for event in births:
            a,b,child=event.actors
            self.assertEqual(w.agents[child].parents,(a,b))
            self.assertEqual(s.by_member[a],s.by_member[b])
            self.assertIn(s.households[s.by_member[a]].event,event.causes)
        for h in s.households.values():
            self.assertEqual(w.agents[h.a].relations[h.b],w.agents[h.b].relations[h.a])
            self.assertEqual(w.events[h.event-1].kind,"household_formed")
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_elections_policy_and_conservation(self):
        w=society(False,False);s=w.society;w.day=1
        pop=w._residents();s.elect(w,1,pop[1]);c=s.councils[1]
        self.assertGreater(c.votes,0);self.assertLessEqual(c.votes,c.electorate)
        w.towns[1].shortage_event=w._emit("food_shortage",1,summary="Test shortage")
        a=pop[1][0];a.health=30;a.gold=0
        before=sum(t.treasury for t in w.towns.values())+sum(a.gold for a in w.agents.values())
        s.govern(w,1,pop[1])
        self.assertEqual(c.policy,"relief");self.assertGreater(a.gold,0)
        self.assertEqual(before,sum(t.treasury for t in w.towns.values())+sum(a.gold for a in w.agents.values()))
        payment=w.events[-1];self.assertEqual(payment.kind,"council_grant")
        self.assertIn(c.policy_event,payment.causes)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_motivation_career_and_skill(self):
        w=society(False,False);s=w.society;a=w.agents[1]
        self.assertIn(s.ambition(a),AMBITIONS)
        self.assertEqual(s.ambition(a),society(False,False).society.ambition(a))
        a.health=20;self.assertEqual(s.goal(w,a),"recover_health")
        self.assertGreater(s.rest_threshold(w,a,30),30)
        people=w._residents()[1];t=w.towns[1];t.shortage_event=w._emit("food_shortage",1,summary="Test shortage")
        for a in people:a.role="artisan";a.action="work:artisan"
        busy={people[0].id};s.careers(w,1,people,busy)
        self.assertEqual(sum(a.role=="farmer" for a in people),1)
        self.assertEqual(people[0].role,"artisan")
        self.assertTrue(any(e.kind=="skill_developed" for e in w.events))

    def test_replay_chunk_and_legacy(self):
        w=society();w.advance(730)
        b=society();b.advance(137);b=World.restore(b.snapshot());b.advance(593)
        self.assertEqual(w.digest(),b.digest())
        self.assertEqual(w.snapshot()["schema"],5)
        for spatial,trade in [(False,False),(False,True),(True,False),(True,True)]:
            old=World(replace(Scenario.demo(),spatial_enabled=spatial,trade_enabled=trade));old.advance(10)
            self.assertNotIn("society",old.snapshot())
            self.assertEqual(old.digest(),World.restore(old.snapshot()).digest())
            new=society(spatial,trade);new.advance(15)
            self.assertEqual(new.digest(),World.restore(new.snapshot()).digest())

    def test_reject_bad_records_and_feature_flags(self):
        w=society();w.advance(14)
        for change in ("duplicate","bad_member","bad_event","bad_votes","bad_policy","bad_flag"):
            raw=w.snapshot();s=raw["society"]
            if change=="duplicate":s["households"].append(dict(s["households"][0]))
            if change=="bad_member":s["households"][0]["b"]=999999
            if change=="bad_event":s["households"][0]["event"]=1
            if change=="bad_votes":s["councils"][0]["votes"]=999999
            if change=="bad_policy":s["councils"][0]["policy"]="unknown"
            if change=="bad_flag":raw["scenario"]["society_enabled"]=False
            with self.subTest(change=change),self.assertRaises(ValueError):World.restore(raw)

    def test_host_api(self):
        from evercore.protocol import dispatch
        w=society();w.advance(8)
        self.assertEqual(dispatch(w,{"op":"society"}),w.get_society())
        self.assertEqual(dispatch(w,{"op":"social_agent","id":1}),w.get_social_agent(1))
        self.assertEqual(dispatch(World(),{"op":"society"}),{"enabled":False})
        with self.assertRaises(ValueError):dispatch(w,{"op":"social_agent","id":True})
        with self.assertRaises(ValueError):dispatch(w,{"op":"society","arbitrary":1})

    def test_studio_social_inspection(self):
        w=society();w.advance(14)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"society.db";WorldStore(path).create(w);studio=Studio(path)
            data=studio.dispatch({"op":"state"})
            self.assertEqual(len(data["society"]["settlements"]),3)
            self.assertIsNotNone(data["society"]["settlements"][0]["council"])
            a=studio.dispatch({"op":"agent","id":1})
            self.assertIn(a["society"]["ambition"],AMBITIONS)
            self.assertEqual(studio.dispatch({"op":"step","days":1})["world"]["day"],15)
            self.assertEqual(WorldStore(path).load()[0].day,15)

if __name__=="__main__":unittest.main()
