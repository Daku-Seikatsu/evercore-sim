from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import os
import tempfile
import unittest

from evercore import World,Scenario,Systems,Resource,Job,Faction,Objective,plan_world
from evercore.gateway import Gateway,Binding,hash_token,AccessDenied,RateExceeded
from evercore.host import Host
from evercore.journal import JournalStore
from evercore.storage import ConflictError

def political_world(**kwargs):
    spec=Systems((Resource("ore","Ore",100,1000),Resource("goods","Goods",0,1000)),
                 jobs=(Job("miner","Miner","farmer","ore"),Job("smith","Smith","farmer","goods")),
                 factions=(Faction("north","North",1,(1,2),"ore",5,1,50,10),Faction("south","South",3,(3,),"ore",5,1,50,10)),
                 politics=True,specialties=True,**kwargs)
    return World(replace(Scenario.demo(),systems=spec))

class ReleaseCandidateTests(unittest.TestCase):
    def test_specialty_assignment_and_replay(self):
        w=political_world()
        eligible=[a for a in w.agents.values() if a.role=="farmer"]
        self.assertEqual({w.get_agent(a.id)["specialty"] for a in eligible},{"miner","smith"})
        before={a.id:w.get_agent(a.id)["specialty"] for a in eligible}
        w.advance(2)
        self.assertEqual(before,{a.id:w.get_agent(a.id)["specialty"] for a in eligible})
        restored=World.restore(w.snapshot())
        w.advance(30);restored.advance(30)
        self.assertEqual(w.digest(),restored.digest())

    def test_treaty_escrow_and_membership_validation(self):
        w=political_world()
        w.transfer_resource(3,1,"ore",80)
        total=sum(s["ore"] for s in w.systems.stock.values())
        event=w.political_action({"op":"treaty","left":"north","right":"south","active":True})["event"]
        # Avoid normal production while testing political flow directly.
        w.day=1;w.systems.politics.tick(w,w.systems)
        self.assertEqual(total,sum(s["ore"] for s in w.systems.stock.values()))
        self.assertEqual(w.systems.stock[3]["ore"],30)
        self.assertIn(event,w.events[-1].causes)
        w.political_action({"op":"affiliate","town":2,"faction":"south"})
        self.assertEqual(w.get_systems()["politics"]["membership"]["2"],"south")
        with self.assertRaises(ValueError):w.political_action({"op":"affiliate","town":1,"faction":"south"})
        restored=World.restore(w.snapshot())
        self.assertEqual(w.digest(),restored.digest())
        raw=w.snapshot();raw["systems"]["politics"]["membership"]["2"]="north"
        with self.assertRaises(ValueError):World.restore(raw)

    def test_autonomous_affiliation(self):
        w=political_world()
        w.transfer_resource(1,3,"ore",80)
        w.transfer_resource(2,3,"ore",80)
        w.day=30;w.systems.politics.tick(w,w.systems)
        self.assertEqual(w.systems.politics.membership[2],"south")
        self.assertEqual(w.events[-1].kind,"faction_affiliation")

    def test_terminal_stop(self):
        w=political_world(objectives=(Objective("finish","Finish","",2,metric="day",outcome="victory"),),stop_on_outcome=True)
        w.advance(10);self.assertEqual(w.day,2)
        digest=w.digest()
        w.advance(1);self.assertEqual(w.digest(),digest)
        with self.assertRaises(ValueError):w.transfer_resource(1,2,"ore",1)
        self.assertEqual(World.restore(w.snapshot()).digest(),digest)

    def test_gateway_isolation_and_permissions(self):
        with tempfile.TemporaryDirectory() as path:
            hosts={}
            for key in ("a","b"):
                store=JournalStore(Path(path)/(key+".db"))
                world=World(replace(Scenario.demo(),spatial_enabled=True,adventure_enabled=True))
                store.create(world);hosts[key]=Host(store)
            reader="a"*32;player="b"*32
            gateway=Gateway(hosts,[Binding(hash_token(reader),"a"),Binding(hash_token(player),"b","player")],requests_per_minute=3)
            with self.assertRaises(AccessDenied):gateway.request(reader,"b",{"op":"status"})
            with self.assertRaises(AccessDenied):gateway.request(player,"b",{"op":"advance","days":1},revision=1)
            with self.assertRaises(AccessDenied):gateway.request(reader,"a",{"op":"adventure_action","command":{"action":"join","actor":1}},revision=1)
            self.assertEqual(gateway.request(reader,"a",{"op":"status"})["revision"],1)
            self.assertEqual(gateway.request(reader,"a",{"op":"status"})["revision"],1)
            self.assertEqual(gateway.request(reader,"a",{"op":"status"})["revision"],1)
            with self.assertRaises(RateExceeded):gateway.request(reader,"a",{"op":"status"})
            self.assertEqual(gateway.request(player,"b",{"op":"status"})["revision"],1)
            with self.assertRaises(ConflictError):gateway.request(player,"b",{"op":"adventure_action","command":{"action":"join","actor":1}},revision=0)
            accepted=gateway.request(player,"b",{"op":"adventure_action","command":{"action":"join","actor":1}},revision=1)
            self.assertEqual(accepted["revision"],2)
            self.assertEqual(hosts["a"].revision,1)

    def test_gateway_rejects_hardlinked_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            primary=JournalStore(path/"primary.db")
            primary.create(World(Scenario.demo()))
            original=Host(primary)
            try:
                os.link(primary.path,path/"alias.db")
            except OSError as exc:
                self.skipTest(f"Hard links unavailable: {exc}")
            alias=Host(JournalStore(path/"alias.db"))
            bindings=[Binding(hash_token("a"*32),"a"),Binding(hash_token("b"*32),"b")]
            with self.assertRaisesRegex(ValueError,"distinct storage"):
                Gateway({"a":original,"b":alias},bindings)

    def test_concurrent_gateway_revisions_commit_only_once(self):
        with tempfile.TemporaryDirectory() as directory:
            store=JournalStore(Path(directory)/"world.db")
            store.create(World(replace(Scenario.demo(),spatial_enabled=True,adventure_enabled=True)))
            host=Host(store)
            token="a"*32
            gateway=Gateway({"world":host},[Binding(hash_token(token),"world","player")])
            def attempt(_):
                try:
                    gateway.request(token,"world",{"op":"adventure_action","command":{"action":"join","actor":1}},revision=1)
                except ConflictError:
                    return "stale"
                return "accepted"
            with ThreadPoolExecutor(max_workers=16) as pool:
                results=list(pool.map(attempt,range(32)))
            self.assertEqual(results.count("accepted"),1)
            self.assertEqual(results.count("stale"),31)
            restored,revision=store.load()
            self.assertEqual((host.revision,revision),(2,2))
            self.assertEqual(host.world.digest(),restored.digest())

    def test_mixed_profile_replay(self):
        prompts=(
            "An orbital space station with life support failures",
            "A campus academy with students",
            "A zombie outbreak with quarantine",
            "A dystopian society with restricted trade and public competitions",
            "A coastal metropolis with factories and commerce",
            "A peaceful medieval farming village",
        )
        for prompt in prompts:
            for seed in (0,5,11):
                with self.subTest(prompt=prompt,seed=seed):
                    plan=plan_world(prompt,backend="offline",seed=seed,settlements=5,population=150,systems=True)
                    scenario=replace(plan.scenario,spatial_enabled=True,trade_enabled=True,society_enabled=True,adventure_enabled=True)
                    original=World(scenario,seed)
                    original.advance(90)
                    restored=World.restore(original.snapshot())
                    original.advance(90)
                    restored.advance(90)
                    self.assertEqual(original.digest(),restored.digest())

    def test_politics_journal_roundtrip(self):
        with tempfile.TemporaryDirectory() as path:
            w=political_world();s=JournalStore(Path(path)/"w.db");rev=s.create(w)
            _,rev=s.append(w,rev,{"op":"political_action","command":{"op":"treaty","left":"north","right":"south","active":True}})
            _,rev=s.append(w,rev,{"op":"advance","days":2})
            restored,r=s.load();self.assertEqual((restored.digest(),r),(w.digest(),rev))
