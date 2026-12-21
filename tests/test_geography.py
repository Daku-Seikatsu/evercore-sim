"""Spatial engine acceptance: terrain, path walking, escrow, causal replay."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from evercore import World, Scenario, WorldStore
from evercore.geography import Geography, WIDTH, HEIGHT, STEP
from evercore.trade import tick_trade
from evercore.studio import Studio
from evercore.model import Quest

def spatial(trade=True):
    return World(replace(Scenario.demo(),spatial_enabled=True,trade_enabled=trade),42)

class GeographyTests(unittest.TestCase):
    def test_seeded_grid_path_and_boundaries(self):
        w=spatial();g=w.geo
        same=spatial().geo
        self.assertEqual(g.grid,same.grid)
        self.assertNotEqual(g.grid,Geography(w.scenario,43).grid)
        self.assertEqual(len(g.grid),HEIGHT); self.assertTrue(all(len(r)==WIDTH for r in g.grid))
        self.assertIn("~","".join(g.grid));self.assertIn("f","".join(g.grid))
        for t in g.towns:
            for u in g.towns:
                p=g.route(t,u)
                self.assertEqual((p[0],p[-1]),(g.towns[t],g.towns[u]))
                self.assertTrue(all(abs(a[0]-b[0])+abs(a[1]-b[1])==1 for a,b in zip(p,p[1:])))
                self.assertEqual(g.position(p,g.duration(p)),p[-1])

    def test_population_footprints(self):
        w=spatial();p=w._residents();before=w.geo.footprints(p)
        p[1]=p[1]*4;after=w.geo.footprints(p)
        self.assertGreater(len(after[1]),len(before[1]))
        occupied=[xy for cells in after.values() for xy in cells]
        self.assertEqual(len(occupied),len(set(occupied)))

    def test_trade_escrow_visible_and_arrival(self):
        w=spatial();g=w.geo
        w.day=7;w.towns[1].food=500;w.towns[2].food=0;w.towns[3].food=0
        total_food=sum(t.food for t in w.towns.values());total_gold=sum(t.treasury for t in w.towns.values())
        tick_trade(w,w._residents())
        self.assertIn(1,g.shipments)
        s=g.shipments[1];cargo=s.cargo
        self.assertGreater(cargo,0)
        self.assertEqual(w.towns[2].food,0)
        self.assertEqual(sum(t.food for t in w.towns.values())+cargo,total_food)
        self.assertEqual(sum(t.treasury for t in w.towns.values())+cargo,total_gold)
        self.assertEqual(g.marker(w,w.agents[s.actor])[:2],g.towns[1])
        checkpoint=World.restore(w.snapshot());self.assertEqual(checkpoint.digest(),w.digest())
        w.day+=g.duration(g.route(s.seller,s.buyer));g.tick(w,w._residents())
        self.assertTrue(s.delivered);self.assertEqual(w.towns[2].food,cargo)
        self.assertEqual(sum(t.food for t in w.towns.values()),total_food)
        self.assertEqual(sum(t.treasury for t in w.towns.values()),total_gold)
        self.assertIn(s.event,w.events[w.routes[0].last_event-1].causes)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_exploration_and_replay(self):
        w=spatial();w.advance(1)
        self.assertGreater(len(w.geo.expeditions),0)
        before=w.snapshot();w.advance(29)
        b=World.restore(before);b.advance(29)
        self.assertEqual(w.digest(),b.digest());self.assertEqual(len(w.geo.discovered),len(w.towns))
        self.assertTrue(all(w.events[e-1].kind=="site_discovered" for e in w.geo.discovered.values()))

    def test_quest_travel_gate(self):
        w=spatial();g=w.geo
        a=next(a for a in w.agents.values() if a.town==1)
        w.day=1
        e=w._emit("quest_accepted",3,(a.id,),summary="Test travel")
        q=Quest(1,"relief",3,1,10,1,30,1,agent=a.id,donor=2,accepted=e,status="accepted")
        p=g.quest_path(w,q)
        self.assertIn(g.towns[2],p);self.assertEqual(p[-1],g.towns[3])
        self.assertFalse(g.quest_ready(w,q))
        w.day+=g.duration(p);self.assertTrue(g.quest_ready(w,q))

    def test_legacy_and_bad_spatial_snapshots(self):
        for trade in (False,True):
            w=World(replace(Scenario.demo(),trade_enabled=trade))
            w.advance(10);self.assertEqual(w.snapshot()["schema"],3 if trade else 2)
            self.assertEqual(World.restore(w.snapshot()).digest(),w.digest())
        w=spatial(False);w.advance(1)
        raw=w.snapshot();raw["geography"]["expeditions"][0]["actor"]=9999
        with self.assertRaises(ValueError): World.restore(raw)
        raw=w.snapshot();raw["geography"]["discovered"]=[[1,1]]
        with self.assertRaises(ValueError): World.restore(raw)

    def test_studio_view_and_track(self):
        w=spatial();w.advance(3)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"world.db";WorldStore(path).create(w)
            studio=Studio(path)
            s=studio.dispatch({"op":"state","track":1})
            self.assertEqual(s["geography"]["width"],WIDTH)
            self.assertEqual(s["tracked"]["id"],1)
            self.assertEqual(studio.dispatch({"op":"agent","id":1})["position"],s["tracked"])
            with self.assertRaises(ValueError): studio.dispatch({"op":"state","track":False})
            self.assertEqual(studio.dispatch({"op":"step","days":1})["world"]["day"],4)
            self.assertEqual(WorldStore(path).load()[0].day,4)

if __name__=="__main__": unittest.main()
