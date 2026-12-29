"""Living-clock scheduling, legacy replay, save boundaries and local Studio."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from evercore.genesis import GenesisWorld, living_clock, validate, interaction_work, MAX_DAY
from evercore.genesis_planner import attr, entity, group, rule, effect, trial
from evercore.genesis_lab import lab
from evercore.genesis_native import compile_native
from evercore.genesis_store import GenesisStore
from evercore.genesis_studio import GenesisStudio
from evercore.storage import ConflictError


def parcel_world():
    return {"schema":1,"name":"Hourly courier","width":16,"height":8,"capacity":16,
            "types":[entity("courier","Courier",attr("ink",0),attr("energy",20)),
                     entity("depot","Depot",attr("ink",20)),
                     entity("observer","Observer")],
            "groups":[group("courier",1,0,1),group("depot",1,10,1),group("observer",1,1,4)],
            "rules":[rule("walk","Walk to depot","courier",[effect("approach")],target="depot",radius=16,priority=30),
                     rule("collect","Collect ink","courier",[effect("transfer","ink",2,side="target")],target="depot",radius=0,priority=50),
                     rule("tire","Daily energy","courier",[effect("add","energy",-1)],priority=20),
                     rule("signal","Daily signal","observer",[effect("emit")],priority=10)]}


class ClockTests(unittest.TestCase):
    def test_more_movement_not_more_resources(self):
        original=parcel_world();before=deepcopy(original)
        pack=living_clock(original,2)
        self.assertEqual(original,before)
        self.assertEqual(pack["clock"],{"movement":[{"rule":"walk","hours":2,"start":0,"end":23}],"daily":[]})
        self.assertEqual(pack["rules"],original["rules"])
        w=GenesisWorld(pack)
        for hour in range(1,24):
            w.advance_hours()
            self.assertEqual((w.day,w.hour),(0,hour))
            self.assertEqual(w.entities[1]["x"],min(10,hour//2))
            self.assertEqual(w.entities[1]["attrs"],{"ink":0,"energy":20})
            self.assertEqual(sum(e["attrs"].get("ink",0) for e in w.entities.values()),20)
        w.advance_hours()
        self.assertEqual((w.day,w.hour),(1,0))
        self.assertEqual(w.entities[1]["attrs"],{"ink":2,"energy":19})
        self.assertEqual(sum(e["attrs"].get("ink",0) for e in w.entities.values()),20)
        counts=Counter(e["rule"] for e in w.events)
        self.assertEqual(counts,{"walk":10,"collect":1,"tire":1,"signal":1})
        self.assertTrue(all(p<e["id"] for e in w.events for p in e["parents"]))
        self.assertEqual(w.snapshot()["format"],"evercore-genesis-2")

    def test_mixed_effects_and_daily_interval_never_accelerated(self):
        p=parcel_world()
        p["rules"][0]["effects"].append(effect("add","energy",-1))
        p["rules"][1]["interval"]=2
        upgraded=living_clock(p,1)
        self.assertEqual(upgraded["clock"]["movement"],[])
        w=GenesisWorld(upgraded);w.advance_hours(23)
        self.assertEqual(w.entities[1]["x"],0)
        self.assertEqual(w.entities[1]["attrs"]["energy"],20)
        w.advance_hours()
        self.assertEqual(w.entities[1]["x"],1)
        self.assertEqual(w.entities[1]["attrs"]["energy"],18)
        self.assertNotIn("collect",w.last_activity["active_rules"])

    def test_schedule_windows_daily_phase_and_interval(self):
        p=living_clock(parcel_world(),2)
        p["clock"]["movement"][0].update(start=22,end=3)
        p["clock"]["daily"]=[{"rule":"tire","hour":8}]
        next(r for r in p["rules"] if r["id"]=="tire")["interval"]=2
        w=GenesisWorld(p)
        w.advance_hours(21)
        self.assertEqual(w.entities[1]["x"],1) # 02:00 in overnight window
        w.advance_hours(3)
        self.assertEqual(w.entities[1]["x"],3) # 22:00 then 00:00
        self.assertEqual(w.entities[1]["attrs"]["energy"],20)
        w.advance_hours(7);self.assertEqual(w.entities[1]["attrs"]["energy"],20)
        w.advance_hours();self.assertEqual(w.entities[1]["attrs"]["energy"],19)
        self.assertEqual((w.events[-1]["day"],w.events[-1]["hour"]),(1,8))

    def test_mid_day_replay_batch_save_and_backup(self):
        p=living_clock(parcel_world(),2)
        a=GenesisWorld(p,42);b=GenesisWorld(p,42)
        a.advance(2)
        for _ in range(48):b.advance_hours()
        self.assertEqual(a.digest(),b.digest())
        c=GenesisWorld(p,42);c.advance_hours(7)
        with tempfile.TemporaryDirectory() as root:
            store=GenesisStore(Path(root)/"hour.db");rev=store.create(c)
            d,loaded=store.load();self.assertEqual(rev,loaded);self.assertEqual(c.digest(),d.digest())
            self.assertEqual((d.day,d.hour),(0,7))
            d.advance_hours(41);store.save(d,rev)
            self.assertEqual(d.digest(),a.digest())
            backup=Path(root)/"copy.db";store.backup(backup)
            self.assertEqual(GenesisStore(backup).load()[0].digest(),a.digest())
            with self.assertRaises(ConflictError):store.save(c,rev)

    def test_batched_rollback_and_clock_bounds(self):
        w=GenesisWorld(living_clock(parcel_world()))
        w.advance_hours();snapshot=w.snapshot();activity=w.last_activity;original=w._apply
        def failure(*args):
            original(*args);raise RuntimeError("injected")
        with patch.object(w,"_apply",side_effect=failure):
            with self.assertRaises(RuntimeError):w.advance_hours(3)
        self.assertEqual(w.snapshot(),snapshot);self.assertEqual(w.last_activity,activity)
        for hours in (0,-1,True,2401):
            with self.assertRaises(ValueError):w.advance_hours(hours)
        w.day=MAX_DAY-1;w.hour=23;w.advance_hours()
        self.assertEqual((w.day,w.hour),(MAX_DAY,0))
        with self.assertRaises(ValueError):w.advance_hours()

    def test_reject_invalid_and_expensive_schedules(self):
        source=living_clock(parcel_world())
        for bad in ({"rule":"walk","hours":0,"start":0,"end":23},
                    {"rule":"walk","hours":True,"start":0,"end":23},
                    {"rule":"walk","hours":25,"start":0,"end":23},
                    {"rule":"walk","hours":2,"start":24,"end":23},
                    {"rule":"missing","hours":2,"start":0,"end":23},
                    {"rule":"collect","hours":2,"start":0,"end":23},
                    {"rule":"tire","hours":2,"start":0,"end":23}):
            p=deepcopy(source);p["clock"]["movement"]=[bad]
            with self.subTest(bad=bad),self.assertRaises(ValueError):validate(p)
        p=deepcopy(source);p["clock"]["daily"]=[{"rule":"walk","hour":12}]
        with self.assertRaises(ValueError):validate(p)
        p=deepcopy(source);p["capacity"]=1024
        with self.assertRaisesRegex(ValueError,"work budget"):validate(p)
        with self.assertRaises(ValueError):living_clock(source)
        self.assertGreater(interaction_work(source),interaction_work(parcel_world()))

    def test_restore_rejects_invalid_clock_and_events(self):
        w=GenesisWorld(living_clock(parcel_world()));w.advance_hours(4)
        for change in (lambda p:p.update(hour=24),
                       lambda p:p.update(hour=True),
                       lambda p:p.update(format="evercore-genesis-1"),
                       lambda p:p["events"][0].update(hour=5),
                       lambda p:p["events"][0].update(hour=0),
                       lambda p:p["events"][1].update(hour=1)):
            snap=w.snapshot();change(snap)
            with self.assertRaises(ValueError):GenesisWorld.restore(snap)

    def test_trial_and_lab_count_hourly_work(self):
        p=living_clock(parcel_world())
        t=trial(p,42,2)
        self.assertEqual(t["active_rules"]["walk"],10)
        self.assertEqual(t["active_rules"]["tire"],2)
        self.assertTrue(t["exact_replay"])
        r=lab(p,42,3,2)
        self.assertTrue(r["exact_replay"])
        self.assertEqual(r["stock_pressure"][0]["min_net_change"],0)
        self.assertTrue(all(x["active_rules"]["tire"]==2 for x in r["runs"]))

    def test_studio_clock_step_speed_and_stale_revision(self):
        with tempfile.TemporaryDirectory() as root:
            studio=GenesisStudio(Path(root)/"hour.db")
            upgrade=studio.dispatch({"op":"living_clock","pack":parcel_world(),"hours":2})
            s=studio.dispatch({"op":"create","pack":upgrade["pack"],"seed":42})
            s=studio.dispatch({"op":"step_hour","revision":s["revision"]})
            self.assertEqual(s["world"]["summary"]["hour"],1)
            with self.assertRaises(ConflictError):studio.dispatch({"op":"step_hour","revision":s["revision"]-1})
            with self.assertRaises(ValueError):studio.dispatch({"op":"speed","revision":s["revision"],"value":True})
            with self.assertRaises(ValueError):studio.dispatch({"op":"speed","revision":s["revision"],"value":3})
            studio.dispatch({"op":"speed","revision":s["revision"],"value":5})
            studio.dispatch({"op":"run","revision":s["revision"],"enabled":True})
            studio.tick();self.assertEqual(studio.state()["world"]["summary"]["hour"],6)
            s=studio.dispatch({"op":"step","revision":studio.revision,"days":1})
            self.assertEqual((s["world"]["summary"]["day"],s["world"]["summary"]["hour"]),(1,6))
            self.assertFalse(s["running"])
            self.assertEqual(GenesisStudio(studio.store.path).state()["world"]["summary"],s["world"]["summary"])
            with self.assertRaises(ValueError):studio.dispatch({"op":"living_clock","pack":parcel_world(),"hours":2})

    def test_regular_generation_opt_in_no_model(self):
        with tempfile.TemporaryDirectory() as root:
            studio=GenesisStudio(Path(root)/"hour.db")
            with patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
                studio.dispatch({"op":"generate","prompt":"Crystal workshop","backend":"native","model":"","seed":42,"clock":"living"})
                deadline=time.monotonic()+15
                while studio.state()["job"]["status"]=="pending" and time.monotonic()<deadline:time.sleep(.02)
            job=studio.state()["job"]
            self.assertEqual(job["status"],"ready",job)
            self.assertEqual(job["result"]["pack"]["schema"],2)
            self.assertTrue(job["result"]["trial"]["exact_replay"])
            self.assertEqual(job["result"]["trial"]["state_changes"],{"rule_01":5,"rule_02":5})

    def test_native_starters_with_living_clock(self):
        for name in ("World War VI","Zombie outbreak","Farming village","Crystal workshop"):
            with self.subTest(name=name):
                p=living_clock(compile_native(name)[0]);w=GenesisWorld(p)
                for _ in range(5):w.advance()
                self.assertEqual(w.hour,0)
                self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
                if name=="World War VI":self.assertGreater(w.summary()["counts"].get("refugee",0),0)
                if name=="Zombie outbreak":self.assertGreater(w.summary()["counts"].get("zombie",0),4)
                if name=="Crystal workshop":self.assertEqual(sum(e["attrs"].get("charge",0) for e in w.entities.values()),20)

    def test_legacy_world_never_implicitly_upgraded(self):
        w=GenesisWorld(parcel_world());w.advance(2)
        self.assertEqual(w.entities[1]["x"],2)
        self.assertNotIn("hour",w.snapshot())
        self.assertNotIn("hour",w.summary())
        self.assertEqual(w.snapshot()["format"],"evercore-genesis-1")
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
        with self.assertRaises(ValueError):w.advance_hours()
        w.advance(8)
        # Frozen digest computed from the previous PR head, before the clock.
        self.assertEqual(w.digest(),"86e480c7ea5233757a4727e4ce6d947c7577de7ebc205b3e9e06daf75a9d8257")
