from dataclasses import replace
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from evercore import World, Scenario, WorldStore
from evercore.protocol import dispatch
from evercore.studio import Studio

def world(seed=42, **flags):
    return World(replace(Scenario.demo(),spatial_enabled=True,adventure_enabled=True,**flags),seed)

def joined(seed=42,**flags):
    w=world(seed,**flags)
    w.adventure_action({"action":"join","actor":1})
    return w

class Adventures(unittest.TestCase):
    def test_unjoined_equivalence(self):
        w=world(trade_enabled=True,society_enabled=True)
        old=World(replace(w.scenario,adventure_enabled=False),w.seed)
        w.advance(180);old.advance(180)
        snap=w.snapshot();snap.pop("adventure");snap["schema"]=5;snap["scenario"].pop("adventure_enabled")
        self.assertEqual(snap,old.snapshot())
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_commands_and_atomicity(self):
        w=joined()
        for cmd in ({},{"action":"bogus"},{"action":"join","actor":2},{"action":"travel","town":True},{"action":"buy","item":[]},{"action":"rest","extra":1},{"action":"equip","item":"blade"}):
            before=w.digest()
            with self.assertRaises(ValueError):w.adventure_action(cmd)
            self.assertEqual(before,w.digest())
        w.adventure_action({"action":"rest"})
        with self.assertRaises(ValueError):w.adventure_action({"action":"rest"})
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_travel_exploration_replay(self):
        w=joined(trade_enabled=True,society_enabled=True)
        w.adventure_action({"action":"travel","town":2})
        n=w.geo.duration(w.geo.route(1,2))
        self.assertEqual(w.geo.marker(w,w.agents[1])[2],"player_travel")
        b=World.restore(w.snapshot())
        w.advance(n);b.advance(n)
        self.assertEqual(w.digest(),b.digest());self.assertEqual(w.adventure.location,2)
        w.adventure_action({"action":"explore"})
        n=w.geo.duration(w.adventure.path(w));w.advance(n)
        self.assertEqual(w.adventure.inventory["relic"],1)
        b=World.restore(w.snapshot());w.advance(n);b.advance(n)
        self.assertEqual(w.digest(),b.digest());self.assertIsNone(w.adventure.journey)
        with self.assertRaises(ValueError):w.adventure_action({"action":"explore"})

    def test_trade_gear_and_combat(self):
        w=joined();a=w.agents[1];a.gold=100;t=w.towns[1]
        before=(a.gold+t.treasury,t.food)
        w.adventure_action({"action":"buy","item":"ration"})
        self.assertEqual((a.gold+t.treasury,t.food+1),before)
        w.advance();w.adventure_action({"action":"buy","item":"blade"})
        w.advance();w.adventure_action({"action":"equip","item":"blade"})
        w.advance();a.courage=a.skill=90;a.energy=100
        t.threat=5;t.threat_event=w._emit("road_raid",1,summary="Danger")
        w._issue("patrol",t,t.threat_event)
        q=w.quests[w._active[1,"patrol"]]
        w.adventure_action({"action":"fight"})
        self.assertEqual(t.threat,0);self.assertEqual(w.adventure.inventory["salvage"],1)
        self.assertEqual(q.status,"cancelled");self.assertIn(w.adventure.event,w.events[q.outcome-1].causes)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_claim_and_competition(self):
        w=joined();a=w.agents[1];a.skill=a.courage=90;a.energy=100
        t=w.towns[1];t.threat=5;t.threat_event=w._emit("road_raid",1,summary="Danger")
        w._issue("patrol",t,t.threat_event);q=w.quests[w._active[1,"patrol"]]
        w._quest_tick(w._residents());self.assertEqual(q.status,"open")
        dispatch(w,{"op":"adventure_action","command":{"action":"claim","quest":q.id}})
        self.assertEqual(q.agent,1);self.assertEqual(q.status,"accepted")
        b=World.restore(w.snapshot());self.assertEqual(w.digest(),b.digest())
        w.day=q.due;gold=a.gold;w._quest_tick(w._residents())
        self.assertEqual(q.status,"completed");self.assertEqual(a.gold,gold+q.reward);self.assertFalse(w.adventure.quest)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())
        c=joined();t=c.towns[1];t.threat=5;t.threat_event=c._emit("road_raid",1,summary="Danger")
        c._issue("patrol",t,t.threat_event);c.day=1;c._quest_tick(c._residents())
        self.assertEqual(c.quests[1].status,"accepted");self.assertNotEqual(c.quests[1].agent,1)

    def test_bad_snapshot(self):
        w=joined()
        for key,value in [("location",0),("actor",True),("event",1),("last_day",100),("inventory",{}),("visited",[1]),("equipped",{"blade":True,"armor":False}),("quest",99),("journey",[])]:
            s=w.snapshot();s["adventure"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):World.restore(s)

    def test_studio_revision_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"world.db";WorldStore(path).create(world());s=Studio(path)
            revision=s.revision
            state=s.dispatch({"op":"adventure_action","revision":revision,"command":{"action":"join","actor":1}})
            self.assertEqual(state["adventure"]["player"]["actor"],1)
            with self.assertRaises(ValueError):s.dispatch({"op":"adventure_action","revision":revision,"command":{"action":"rest"}})
            self.assertEqual(Studio(path).state()["revision"],state["revision"])
            self.assertEqual(Studio(path).world.digest(),s.world.digest())

    def test_relief_claim_from_visited_town_and_replay(self):
        w=joined();w.adventure_action({"action":"travel","town":2})
        w.advance(w.geo.duration(w.geo.route(1,2)))
        a=w.agents[1];a.energy=100;a.health=100
        t=w.towns[2];t.food=0;t.shortage_event=w._emit("food_shortage",2,summary="Shortage")
        w.towns[1].food=1000;w._issue("relief",t,t.shortage_event)
        q=w.quests[w._active[2,"relief"]]
        w.adventure_action({"action":"claim","quest":q.id})
        self.assertEqual(w.geo.quest_path(w,q)[0],w.geo.towns[2])
        b=World.restore(w.snapshot())
        self.assertEqual(b.digest(),w.digest())
        self.assertEqual(b.geo.quest_path(b,b.quests[q.id]),w.geo.quest_path(w,q))
        w.day=max(q.due,w.day+w.geo.duration(w.geo.quest_path(w,q)))
        total=sum(t.food for t in w.towns.values())
        w._quest_tick(w._residents())
        self.assertEqual(q.status,"completed");self.assertEqual(w.adventure.location,2)
        self.assertEqual(sum(t.food for t in w.towns.values()),total)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_combat_failure_and_ration(self):
        w=joined();a=w.agents[1];a.gold=100
        w.adventure_action({"action":"buy","item":"armor"})
        w.advance();w.adventure_action({"action":"equip","item":"armor"})
        w.advance();a.courage=20;a.skill=25;a.energy=100
        t=w.towns[1];t.threat=69;t.threat_event=w._emit("road_raid",1,summary="Danger")
        # The lowest random roll is deterministic and guarantees retreat.
        w._rng.seed(2)
        health=a.health
        w.adventure_action({"action":"fight"})
        self.assertEqual(a.health,health-8);self.assertEqual(t.threat,69)
        w.advance();w.adventure_action({"action":"buy","item":"ration"})
        w.advance();a.health=50;w.adventure_action({"action":"use","item":"ration"})
        self.assertEqual(a.health,65);self.assertEqual(w.adventure.inventory["ration"],0)

    def test_http_adventure_auth_and_stale_revision(self):
        from test_studio import server,request
        import re,json
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"world.db";WorldStore(path).create(world());s=Studio(path)
            with server(s) as port:
                _,_,body=request(port,"GET","/")
                token=re.search(rb'name="studio-token" content="([^"]+)"',body).group(1).decode()
                headers={"Content-Type":"application/json","Origin":f"http://127.0.0.1:{port}","X-Studio-Token":token}
                body=json.dumps({"op":"adventure_action","revision":s.revision,"command":{"action":"join","actor":1}})
                bad=dict(headers);bad["Origin"]="https://example.com"
                self.assertEqual(request(port,"POST",body=body,headers=bad)[0],403)
                self.assertEqual(request(port,"POST",body=body,headers=headers)[0],200)
                self.assertEqual(request(port,"POST",body=body,headers=headers)[0],400)
                self.assertEqual(s.world.adventure.actor,1)
