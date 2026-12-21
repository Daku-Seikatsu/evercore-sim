"""Multi-phase preview acceptance; no third-party runtime dependencies."""
from dataclasses import replace
from pathlib import Path
import http.client
import json
import tempfile
import threading
import unittest

from evercore import World, Scenario, Systems, Resource, Job, Faction, Objective
from evercore.client import HostClient
from evercore.host import Host, make_server
from evercore.journal import JournalStore
from evercore.studio import Studio

class PlatformNextTests(unittest.TestCase):
    def world(self, **kwargs):
        return World(replace(Scenario.demo(), systems=Systems(
            (Resource("ore","Ore",100,1000),Resource("parts","Parts",0,1000)), **kwargs)))

    def test_professions_share_workers_without_duplication(self):
        w=self.world(jobs=(Job("one","One","farmer","parts"),Job("two","Two","farmer","parts")))
        pop=w._residents()
        for people in pop.values():
            for a in people:a.role="farmer";a.age=25;a.action="work:farmer"
        w.systems.tick(w,pop,set())
        for tid,people in pop.items():
            self.assertEqual(w.systems.stock[tid]["parts"],len(people))

    def test_faction_reserve_and_aid_conserve_stock(self):
        w=self.world(factions=(Faction("union","Union",1,(1,2,3),"ore",10,1,60,15),))
        w.transfer_resource(2,1,"ore",60)
        before=sum(v["ore"] for v in w.systems.stock.values())
        w.advance(1)
        self.assertEqual(sum(v["ore"] for v in w.systems.stock.values()),before)
        self.assertEqual(w.systems.stock[2]["ore"],55)
        self.assertEqual(w.systems.stock[3]["ore"],90)
        self.assertTrue(any(e.kind=="system_aid" for e in w.events))
        clone=World.restore(w.snapshot())
        clone.advance(3);w.advance(3)
        self.assertEqual(clone.digest(),w.digest())

    def test_multi_metric_and_outcome_latch(self):
        w=self.world(objectives=(
            Objective("residents","Residents","",5,-1,metric="population"),
            Objective("gold","Gold","",0,comparison="at_most",metric="treasury"),
            Objective("win","Win","",2,metric="day",outcome="victory"),
            Objective("loss","Loss","",3,metric="day",outcome="defeat"),
        ))
        w.advance(1)
        self.assertIn("residents",w.systems.completed)
        self.assertNotIn("gold",w.systems.completed)
        self.assertEqual(w.get_systems()["outcome"]["status"],"ongoing")
        w.advance(3)
        self.assertEqual(w.day,4)
        self.assertEqual(w.get_systems()["outcome"]["status"],"victory")
        self.assertIn("loss",w.systems.completed)
        self.assertEqual(World.restore(w.snapshot()).digest(),w.digest())

    def test_invalid_rules_and_legacy_defaults(self):
        for kwargs in ({"metric":"other"},{"metric":"day","town":1},{"metric":"day","resource":"ore"},{"outcome":"other"}):
            fields={"key":"goal","title":"Goal","resource":"","threshold":1};fields.update(kwargs)
            with self.assertRaises(ValueError):Objective(**fields)
        with self.assertRaises(ValueError):
            Faction("union","Union",1,(1,2),aid=5)
        w=self.world(factions=(Faction("union","Union",1,(1,2),"ore",5),),
                     objectives=(Objective("goal","Goal","ore",20),))
        raw=w.snapshot();sys=raw["scenario"]["systems"]
        self.assertNotIn("metric",sys["objectives"][0])
        self.assertNotIn("outcome",sys["objectives"][0])
        self.assertNotIn("reserve",sys["factions"][0])
        self.assertEqual(w.digest(),World.restore(raw).digest())

    def test_journal_feature_replay_and_backup(self):
        w=self.world(jobs=(Job("one","One","farmer","ore"),Job("two","Two","farmer","parts")),
                     objectives=(Objective("day","Day","",2,metric="day",outcome="victory"),))
        with tempfile.TemporaryDirectory() as d:
            store=JournalStore(Path(d)/"world.db",2)
            revision=store.create(w)
            for _ in range(4):_,revision=store.append(w,revision,{"op":"advance","days":1})
            restored,rev=store.load()
            self.assertEqual((restored.digest(),rev),(w.digest(),revision))
            backup=Path(d)/"backup.db";store.backup(backup)
            self.assertEqual(JournalStore(backup).load()[0].digest(),w.digest())

    def test_reader_auth_rate_limit_and_no_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            store=JournalStore(Path(d)/"world.db");store.create(self.world())
            host=Host(store)
            with make_server(host,"a"*32,0,read_token="b"*32,requests_per_minute=2) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    reader=HostClient("b"*32,server.server_port)
                    writer=HostClient("a"*32,server.server_port)
                    rev=reader.query("status")["revision"]
                    with self.assertRaisesRegex(ValueError,"403"):
                        reader.command(rev,"advance",days=1)
                    self.assertEqual(reader.health()["revision"],rev)
                    with self.assertRaisesRegex(ValueError,"429"):reader.health()
                    self.assertEqual(writer.command(rev,"advance",days=1)["revision"],rev+1)
                finally:server.shutdown();thread.join()

    def test_scenario_editor_validates_new_record_types(self):
        with tempfile.TemporaryDirectory() as d:
            studio=Studio(Path(d)/"world.db")
            raw=studio.dispatch({"op":"scenario_example"})
            raw["systems"]["objectives"]= [{"key":"deadline","title":"Deadline","resource":"","threshold":2,
                                            "metric":"day","outcome":"defeat"}]
            self.assertTrue(studio.dispatch({"op":"validate_scenario","scenario":raw})["valid"])
            studio.dispatch({"op":"create_scenario","scenario":raw})
            result=studio.dispatch({"op":"step","days":2})
            self.assertEqual(result["systems"]["outcome"]["status"],"defeat")
