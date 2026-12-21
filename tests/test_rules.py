import hashlib
import io
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from evercore import (World,WorldStore,Scenario,TownSpec,RulePack,ClimateRules,
                      EconomyRules,AgentRules,QuestRules,DemographyRules)
from evercore.engine import canonical
from evercore.protocol import serve

FIXTURE=Path(__file__).parent/"fixtures"/"v01-day45.json"

class RuleTests(unittest.TestCase):
    def test_defaults(self):
        w=World()
        self.assertEqual(w.scenario.rules,RulePack())
        self.assertEqual(w.summary()["rules"],"Balanced")
    def test_custom_roundtrip_and_replay(self):
        r=RulePack.load(Path(__file__).parents[1]/"examples/rules/harsh-frontier.json")
        scenario=replace(Scenario.demo(),rules=r)
        w=World(scenario,42);w.advance(365)
        restored=World.restore(json.loads(canonical(w.snapshot())))
        self.assertEqual(restored.scenario.rules,r)
        self.assertEqual(restored.digest(),w.digest())
        w.advance(90);restored.advance(90)
        self.assertEqual(restored.digest(),w.digest())
    def test_rules_change_outcomes(self):
        a=World(seed=42)
        b=World(replace(Scenario.demo(),rules=RulePack.from_dict({"economy":{"farm_base_yield":1}})),42)
        a.advance(80);b.advance(80)
        self.assertNotEqual([t.food for t in a.towns.values()],[t.food for t in b.towns.values()])
    def test_disabled_patrol(self):
        rules=RulePack.from_dict({"quests":{"patrol_enabled":False}})
        w=World(replace(Scenario.demo(),rules=rules,raid_chance=100),42);w.advance(365)
        self.assertTrue(any(e.kind=="road_raid" for e in w.events))
        self.assertFalse(any(q.kind=="patrol" for q in w.quests.values()))
    def test_reward_and_deadline(self):
        r=RulePack.from_dict({"quests":{"relief_reward":88,"deadline_days":15,"duration_days":4}})
        w=World(replace(Scenario.demo(),rules=r))
        t=w.towns[1];event=w._emit("food_shortage",1,summary="Shortage")
        w._issue("relief",t,event)
        q=w.quests[1]; self.assertEqual((q.reward,q.deadline),(88,15))
        self.assertEqual(World.restore(w.snapshot()).digest(),w.digest())
    def test_invalid_config(self):
        for bad in [
            {"economy":{"farm_base_yield":True}},
            {"economy":{"warehouse_days":1}},
            {"climate":{"drought_min_days":15,"drought_max_days":2}},
            {"quests":{"duration_days":10,"deadline_days":10}},
            {"quests":{"relief_enabled":"false"}},
            {"quests":{"shortage_days":6,"recovery_days":3}},
            {"economy":{"warehouse_days":5},"quests":{"donor_offer_days":5}},
            {"quests":{"arbitrary_code":"eval(1)"}},
            {"unknown":{}},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                RulePack.from_dict(bad)
    def test_oversize_rulepack(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"rules.json"; p.write_bytes(b"x"*32001)
            with self.assertRaises(ValueError): RulePack.load(p)
    def test_schema_two_requires_rules(self):
        s=World().snapshot();s["scenario"].pop("rules")
        with self.assertRaises(ValueError): World.restore(s)
    def test_v1_replay_real_fixture(self):
        old=json.loads(FIXTURE.read_text())
        self.assertEqual(old["schema"],1)
        w=World.restore(old); self.assertEqual(w.scenario.rules,RulePack())
        self.assertEqual(w.snapshot()["schema"],2)
        w.advance(45)
        actual=w.snapshot(); actual["schema"]=1;actual["scenario"].pop("rules")
        digest=hashlib.sha256(canonical(actual).encode()).hexdigest()
        self.assertEqual(digest,(FIXTURE.parent/"v01-day90.sha256").read_text().strip())
    def test_v1_cannot_smuggle_custom_rules(self):
        old=json.loads(FIXTURE.read_text());old["scenario"]["rules"]={"name":"tampered"}
        with self.assertRaises(ValueError): World.restore(old)
    def test_big_starting_food_restores(self):
        w=World(Scenario("Large",(TownSpec("North",9995,100,food_days=90),TownSpec("South",5)),10000))
        self.assertEqual(w.towns[1].food,899550)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

class ObservationTests(unittest.TestCase):
    def test_filtered_agents_cursor_no_duplicates(self):
        w=World(); cursor=0; found=[]
        while True:
            p=w.query_agents(after=cursor,limit=3,role="farmer",town=1,alive=True)
            self.assertTrue(all(a["role"]=="farmer" and a["town"]==1 for a in p["items"]))
            found.extend(a["id"] for a in p["items"]); cursor=p["next"]
            if p["exhausted"]: break
        expected=[a.id for a in w.agents.values() if a.role=="farmer" and a.town==1 and a.alive]
        self.assertEqual(found,expected)
    def test_observations_are_detached(self):
        w=World();before=w.digest()
        page=w.query_agents(limit=1);page["items"][0]["gold"]=999999
        page["items"][0]["memory"].append(999)
        detail=w.get_agent(1);detail["name"]="fake"
        self.assertEqual(w.digest(),before)
    def test_quest_and_event_filter(self):
        w=World();w.advance(365)
        q=w.query_quests(status="completed",limit=3)["items"][0]
        self.assertEqual(q,w.get_quest(q["id"]))
        p=w.query_events(quest=q["id"],limit=100)
        self.assertTrue(p["items"]);self.assertTrue(all(e["quest"]==q["id"] for e in p["items"]))
    def test_reject_invalid_filters(self):
        w=World()
        for fn,options in [(w.query_agents,{"role":"bogus"}),(w.query_agents,{"alive":"true"}),
                           (w.query_agents,{"limit":101}),(w.query_events,{"after":-1}),
                           (w.query_quests,{"status":"done"}),(w.query_agents,{"town":99})]:
            with self.assertRaises(ValueError):fn(**options)
    def test_new_protocol_operations(self):
        w=World();out=io.StringIO()
        serve(w,io.BytesIO(b'{"op":"agents","limit":2}\n{"op":"agent","id":1}\n{"op":"rules"}\n{"op":"quests","status":"bad"}\n'),out)
        replies=[json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(replies[0]["result"]["items"]),2)
        self.assertEqual(replies[1]["result"]["id"],1)
        self.assertEqual(replies[2]["result"]["name"],"Balanced")
        self.assertFalse(replies[3]["ok"])
    def test_filtered_scan_cap(self):
        w=World(Scenario("Large",(TownSpec("North",6000),TownSpec("South",5)),6005))
        first=w.query_agents(town=2,limit=1)
        self.assertEqual(first,{"items":[],"next":5000,"exhausted":False})
        second=w.query_agents(town=2,after=first["next"],limit=1)
        self.assertEqual(second["items"][0]["town"],2)

class RecoveryTests(unittest.TestCase):
    def test_backup_preserves_revision_and_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=WorldStore(Path(tmp)/"world.db"); w=World();source.create(w,now=100)
            w.advance(30);source.save(w,1,now=200)
            destination=Path(tmp)/"backup.db"; info=source.backup(destination)
            restored,rev,anchor=WorldStore(destination).load()
            self.assertEqual((rev,anchor,info["day"]),(2,200,30))
            self.assertEqual(restored.digest(),w.digest())
            with self.assertRaises(FileExistsError):source.backup(destination)
    def test_sqlite_legacy_migration_preserves_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"legacy.db"; store=WorldStore(src); store.create(World(),now=100)
            legacy=FIXTURE.read_text()
            with closing(sqlite3.connect(src)) as db, db:
                db.execute("UPDATE world SET payload=?,digest=?,revision=4 WHERE id=1",
                           (legacy,hashlib.sha256(legacy.encode()).hexdigest()))
            dest=Path(tmp)/"migrated.db"; info=store.migrate(dest)
            self.assertEqual((info["schema"],info["revision"],info["saved_at"],info["day"]),(2,1,100,45))
            with closing(sqlite3.connect(src)) as db, db:
                self.assertEqual(json.loads(db.execute("SELECT payload FROM world").fetchone()[0])["schema"],1)
            with closing(sqlite3.connect(dest)) as db, db:
                self.assertEqual(json.loads(db.execute("SELECT payload FROM world").fetchone()[0])["schema"],2)
            self.assertEqual(WorldStore(dest).load()[0].digest(),store.load()[0].digest())
            with self.assertRaises(FileExistsError):store.migrate(dest)
    def test_backup_rejects_corrupt_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=WorldStore(Path(tmp)/"world.db");src.create(World())
            with closing(sqlite3.connect(src.path)) as db, db:db.execute("UPDATE world SET digest='bad'")
            target=Path(tmp)/"backup.db"
            with self.assertRaises(ValueError):src.backup(target)
            self.assertFalse(target.exists())
