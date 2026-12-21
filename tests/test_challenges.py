"""Regression for scenario relevance, escrow, deterministic replay, and strict authoring."""
from dataclasses import replace,asdict
from copy import deepcopy
import unittest
from evercore import World,Scenario,Challenge,plan_world
from evercore.prompt_world import _compile,infer_constraints
from test_prompt_world import draft,local_server,envelope

DYSTOPIA=("A post-apocalyptic dystopian nation with a wealthy central city surrounded by thirteen districts, "
          "each specializing in agriculture, mining, fishing, technology or manufacturing. "
          "Most residents face forced labor, food shortages, surveillance and restricted movement. "
          "Twelve districts send contestants to an annual public arena competition; black markets, underground resistance and conspiracies exist.")

class ChallengeTests(unittest.TestCase):
    def test_dystopian_prompt_regression(self):
        p=plan_world(DYSTOPIA,backend="offline")
        self.assertEqual(len(p.scenario.towns),14)
        self.assertEqual((p.scenario.drought_chance,p.scenario.raid_chance),(0,0))
        self.assertFalse(p.scenario.rules.quests.relief_enabled)
        self.assertGreater(p.scenario.towns[0].treasury,p.scenario.towns[1].treasury)
        self.assertEqual(p.scenario.towns[1].sector,"manufacturing")
        self.assertEqual(len(p.scenario.challenges),8)
        w=p.create_world(365)
        kinds={q.kind for q in w.quests.values()}
        self.assertEqual(kinds,{c.kind for c in p.scenario.challenges})
        self.assertFalse(any(e.kind in ("drought","road_raid","food_shortage") for e in w.events))
        self.assertTrue(any(e.kind=="activity_resolved" for e in w.events))
        self.assertTrue(any(e.kind=="activity_setback" for e in w.events))
        self.assertEqual(w.snapshot()["schema"],7)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_different_settings(self):
        prompts=("An orbital space station with life support failures","A campus academy with students","A zombie outbreak with quarantine")
        signatures=[]
        for text in prompts:
            p=plan_world(text,backend="offline")
            w=p.create_world(90);signatures.append({q.kind for q in w.quests.values()})
            self.assertTrue(signatures[-1]);self.assertEqual(p.scenario.drought_chance,0)
            self.assertFalse(any(q.kind in ("relief","patrol") for q in w.quests.values()))
        self.assertFalse(signatures[0]&signatures[1]);self.assertFalse(signatures[1]&signatures[2])

    def test_explicit_drought_and_relief_retained(self):
        p=plan_world("A space colony with drought and food relief convoys and road raids",backend="offline")
        self.assertGreater(p.scenario.drought_chance,0);self.assertGreater(p.scenario.raid_chance,0)
        self.assertTrue(p.scenario.rules.quests.relief_enabled)

    def test_authored_model_templates(self):
        raw=draft();raw["challenges"]=[asdict(Challenge("equipment","Repair damaged equipment",interval=3,benefit_stat="skill"))]
        prompt="An original workshop world"
        with local_server([(200,{},envelope(raw))]) as (port,requests):
            p=plan_world(prompt,backend="ollama",port=port)
        self.assertEqual(p.scenario.challenges[0].key,"equipment")
        self.assertEqual(p.scenario.drought_chance,0)
        self.assertIn("challenges",requests[0][1]["format"]["properties"])
        w=p.create_world(30);self.assertTrue(w.query_quests(kind="activity_equipment")["items"])
        invalid=deepcopy(raw);invalid["challenges"][0]["impact_stat"]="__class__"
        with self.assertRaises(ValueError):_compile(invalid,prompt,infer_constraints(prompt),42,"offline",None)

    def test_validation_and_tamper(self):
        for fields in ({"key":"../bad"},{"interval":True},{"benefit":31},{"approach":"exec"},{"sector":"bad"},{"trigger":"eval"}):
            with self.subTest(fields=fields),self.assertRaises(ValueError):Challenge(**({"key":"x","title":"X"}|fields))
        with self.assertRaises(ValueError):replace(Scenario.demo(),challenges=(Challenge("x","X"),Challenge("x","Y")))
        w=plan_world(DYSTOPIA,backend="offline").create_world(60)
        raw=w.snapshot();raw["events"][w.quests[1].cause-1]["kind"]="food_shortage"
        with self.assertRaises(ValueError):World.restore(raw)
        raw=w.snapshot();raw["schema"]=2
        with self.assertRaises(ValueError):World.restore(raw)

    def test_actual_effect_and_escrow(self):
        from evercore.challenges import resolve
        c=Challenge("repair","Repair equipment",reward=25,impact=10,benefit=20,difficulty=20)
        w=World(replace(Scenario.demo(),challenges=(c,)));t=w.towns[1];a=w.agents[1]
        a.energy=50;a.skill=100
        root=w._emit(c.origin,1,(a.id,),summary="Equipment breakdown")
        gold=t.treasury+a.gold
        w._issue(c.kind,t,root);q=w.quests[1]
        self.assertEqual(t.treasury+a.gold+q.reward,gold)
        q.status="accepted";q.agent=a.id;q.due=w.day+w.scenario.rules.quests.duration_days
        q.accepted=w._emit("quest_accepted",1,(a.id,),(q.opening,),summary="Accepted",quest=q.id)
        resolve(w,q,c,a)
        self.assertEqual(q.status,"completed");self.assertEqual(a.energy,70)
        self.assertEqual(t.treasury+a.gold,gold)
        self.assertIn(root,[e["id"] for e in w.explain(q.outcome)["events"]])

    def test_combined_features_replay(self):
        p=plan_world("A dystopian city with 3 towns and 90 people, surveillance and industry",backend="offline")
        s=replace(p.scenario,spatial_enabled=True,trade_enabled=True,society_enabled=True,adventure_enabled=True)
        a=World(s);a.adventure_action({"action":"join","actor":1});a.advance(40)
        b=World.restore(a.snapshot());a.advance(40);b.advance(40)
        self.assertEqual(a.digest(),b.digest())
        self.assertTrue(a.story_arcs()["arcs"])
        self.assertEqual(a.snapshot()["schema"],7)
