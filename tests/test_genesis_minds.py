"""Opt-in agent decisions, durable bounded memories and legacy compatibility."""
from copy import deepcopy
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from collections import Counter

from evercore.genesis import GenesisWorld, autonomous_minds, living_agents, validate, interaction_work
from evercore.genesis_minds import MAX_MEMORY, MAX_RELATIONS, TRAITS, routine
from evercore.genesis_planner import entity, attr, group, rule, effect, condition
from evercore.genesis_native import compile_native
from evercore.genesis_studio import GenesisStudio
from evercore.storage import ConflictError


def village():
    return {"schema":1,"name":"Mindful couriers","width":12,"height":8,"capacity":16,
            "types":[entity("courier","Courier",attr("charge",0,max=20)),
                     entity("depot","Depot",attr("charge",20,max=20))],
            "groups":[group("courier",6,5,3),group("depot",1,2,3),group("depot",1,8,3)],
            "rules":[rule("chat","Conversation","courier",[effect("emit")],target="courier",radius=4,priority=90),
                     rule("route","Travel to depot","courier",[effect("approach")],target="depot",radius=12,priority=50),
                     rule("wandering","Explore","courier",[effect("wander")],priority=30),
                     rule("collect","Collect charge","courier",[effect("transfer","charge",2,side="target")],target="depot",radius=0,priority=80)]}


class AutonomousMindsTests(unittest.TestCase):
    def test_individual_route_and_rhythm(self):
        base=village();before=deepcopy(base);pack=autonomous_minds(base)
        self.assertEqual(base,before)
        self.assertEqual(pack["minds"]["types"],["courier"])
        self.assertEqual(pack["schema"],4)
        self.assertGreater(interaction_work(pack),interaction_work(living_agents(base)))
        w=GenesisWorld(pack,42)
        initial=w.mind_summaries()
        self.assertEqual(len(initial),6)
        self.assertEqual(len({tuple(x["traits"].values()) for x in initial}),6)
        self.assertGreater(len({x["shift"] for x in initial}),1)
        w.advance_hours(2)
        goals=[m["goal"] for m in w.mind_summaries()]
        self.assertEqual({g["rule"] for g in goals},{"route"})
        self.assertEqual({g["target"] for g in goals},{7,8}) # personal tie break
        self.assertEqual({g["status"] for g in goals},{"moved"})
        self.assertTrue(all(abs(e["x"]-5)==1 and e["y"]==3 for e in list(w.entities.values())[:6]))
        self.assertEqual(Counter(e["rule"] for e in w.events)["wandering"],0)
        self.assertTrue(all(m["contacts"]>0 for m in w.mind_summaries()))
        self.assertEqual({routine(w.mind_view(1),h) for h in range(24)},{"rest","work","social","explore"})
        self.assertEqual(w.mind_view(1)["traits"],initial[0]["traits"])
        w.advance_hours(22)
        self.assertEqual(sum(e["attrs"]["charge"] for e in w.entities.values()),40)
        self.assertTrue(any(e["rule"]=="collect" for e in w.events))
        self.assertEqual(w.mind_view(1)["attributes"],w.entities[1]["attrs"])

    def test_social_ties_resolve_equal_distance_without_skipping_conversation(self):
        p=village();p["rules"]=[p["rules"][0]]
        a=GenesisWorld(autonomous_minds(p),42);a.advance_hours(2)
        chats=[e for e in a.events if e["rule"]=="chat"]
        self.assertEqual(len(chats),6)
        self.assertGreater(len({e["target"] for e in chats}),1)
        first=a.mind_view(1)
        self.assertTrue(first["relations"])
        a.advance_hours(4)
        self.assertEqual(len([e for e in a.events if e["rule"]=="chat"]),12)
        self.assertEqual(a.digest(),GenesisWorld.restore(a.snapshot()).digest())

    def test_minds_not_allowed_to_suppress_mixed_or_conserving_effects(self):
        base=village()
        # Mixed effects retain their authored daily schedule and never compete
        # as movement choices even when their actor has a mind.
        base["rules"].append(rule("mixed","Daily work cost","courier",
                                  [effect("wander"),effect("add","charge",-1)],priority=10))
        w=GenesisWorld(autonomous_minds(base));w.advance_hours(24)
        self.assertTrue(any(e["rule"]=="mixed" for e in w.events))
        self.assertNotIn("mixed",{m["goal"]["rule"] for m in w.mind_summaries()})
        self.assertTrue(all(e["attrs"]["charge"]>=0 for e in w.entities.values()))
        crystal=GenesisWorld(autonomous_minds(compile_native("Crystal workshop")[0]),42)
        for _ in range(10):
            crystal.advance()
            self.assertEqual(sum(e["attrs"]["charge"] for e in crystal.entities.values()),20)
        self.assertEqual(crystal.entities[3]["attrs"]["charge"],20)
        self.assertEqual(crystal.mind_view(1)["goal"]["status"],"idle")

    def test_durable_bounded_memory_and_relations(self):
        types=[entity("host","Host")]+[entity(f"guest_{i}",f"Guest {i}") for i in range(10)]
        p={"schema":1,"name":"Meeting","width":8,"height":8,"capacity":16,"types":types,
           "groups":[group(t["id"],1,3,3) for t in types],
           "rules":[rule(f"visit_{i}","Meet guest","host",[effect("emit")],target=f"guest_{i}",radius=0,priority=i) for i in range(10)]}
        p=autonomous_minds(p);p["minds"]["types"]=[t["id"] for t in types]
        with patch("evercore.genesis.MAX_EVENTS",8):
            w=GenesisWorld(p);w.advance_hours(2)
            profile=w.mind_view(1)
            self.assertEqual(len(profile["memory"]),MAX_MEMORY)
            self.assertEqual(len(profile["relations"]),MAX_RELATIONS)
            self.assertEqual(len(w.events),8)
            self.assertTrue(all(x["score"]==1 and x["count"]==1 for x in profile["relations"]))
            w.advance_hours(4)
            self.assertEqual(len(w.mind_view(1)["memory"]),MAX_MEMORY)
            self.assertEqual(len(w.mind_view(1)["relations"]),MAX_RELATIONS)
            restored=GenesisWorld.restore(w.snapshot())
            self.assertEqual(restored.mind_view(1),w.mind_view(1))
            self.assertEqual(restored.digest(),w.digest())
            profile["traits"]["caution"]=999
            self.assertNotEqual(w.mind_view(1)["traits"]["caution"],999)

    def test_conversion_preserves_identity_spawn_and_remove(self):
        p={"schema":1,"name":"Identity lifecycle","width":8,"height":8,"capacity":8,
           "types":[entity("a","A"),entity("b","B"),entity("object","Object")],
           "groups":[group("a",1,2,2),group("b",1,4,4)],
           "rules":[rule("turn","Change type","a",[effect("convert",type="b")],priority=50),
                    rule("spawn","Spawn A","b",[effect("spawn",type="a")],priority=40),
                    rule("retire","Retire","b",[effect("remove")],priority=30)]}
        p=autonomous_minds(p);p["minds"]["types"]=["a","b"]
        w=GenesisWorld(p,42);old=w.mind_view(1)["traits"];w.advance()
        self.assertEqual(w.entities[1]["type"],"b")
        self.assertEqual(w.mind_view(1)["traits"],old)
        self.assertNotIn(2,w.entities)
        self.assertEqual({m["id"] for m in w.mind_summaries()},set(w.entities))
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())

    def test_replay_rollback_and_invalid_snapshot(self):
        p=autonomous_minds(village());a=GenesisWorld(p,42);b=GenesisWorld(p,42)
        a.advance(3)
        for _ in range(7):b.advance_hours()
        b=GenesisWorld.restore(b.snapshot())
        for _ in range(65):b.advance_hours()
        self.assertEqual(a.digest(),b.digest())
        snap=b.snapshot()
        for mutate in (
            lambda s:s["minds"].pop(),
            lambda s:s["minds"][0]["traits"].update(curiosity=True),
            lambda s:s["minds"][0]["traits"].update(curiosity=(s["minds"][0]["traits"]["curiosity"]+1)%101),
            lambda s:s["minds"][0]["goal"].update(rule="collect"),
            lambda s:s["minds"][0]["goal"].update(target=999),
            lambda s:s["minds"][0]["memory"].append(deepcopy(s["minds"][0]["memory"][-1])),
            lambda s:s["minds"][0]["relations"][0].update(score=101),
            lambda s:s.update(format="evercore-genesis-3")):
            bad=deepcopy(snap);mutate(bad)
            with self.assertRaises(ValueError):GenesisWorld.restore(bad)
        original=b._apply
        def fail(*args):
            original(*args);raise RuntimeError("injected")
        with patch.object(b,"_apply",side_effect=fail):
            with self.assertRaises(RuntimeError):b.advance_hours(4)
        self.assertEqual(b.snapshot(),snap)
        for change in (lambda p:p["minds"].update(types=[]),lambda p:p["minds"].update(types=["missing"]),
                       lambda p:p["minds"].update(types=["courier","courier"]),
                       lambda p:p["minds"].update(unknown=True)):
            invalid=deepcopy(p);change(invalid)
            with self.assertRaises(ValueError):validate(invalid)
        with self.assertRaises(ValueError):living_agents(p)

    def test_studio_read_only_profiles_and_no_model(self):
        with tempfile.TemporaryDirectory() as folder,patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
            studio=GenesisStudio(Path(folder)/"minds.db")
            studio.dispatch({"op":"generate","prompt":"Farming village","backend":"native","model":"unused","seed":42,"clock":"minds"})
            deadline=time.monotonic()+15
            while studio.state()["job"]["status"]=="pending" and time.monotonic()<deadline:time.sleep(.01)
            job=studio.state()["job"];self.assertEqual(job["status"],"ready",job)
            self.assertEqual(job["result"]["pack"]["schema"],4)
            state=studio.dispatch({"op":"create","pack":job["result"]["pack"],"seed":42})
            for _ in range(2):state=studio.dispatch({"op":"step_hour","revision":state["revision"]})
            first=state["world"]["minds"][0];self.assertNotIn("memory",first)
            req={"op":"mind","revision":state["revision"],"entity":first["id"]}
            mind=studio.dispatch(req)["mind"]
            self.assertEqual(mind["traits"],first["traits"])
            self.assertEqual(GenesisStudio(studio.store.path).dispatch(req)["mind"],mind)
            with self.assertRaises(ConflictError):studio.dispatch({**req,"revision":0})
            with self.assertRaises(ValueError):studio.dispatch({**req,"entity":True})

    def test_native_starters_and_journal_bounds(self):
        for name in ("World War VI","Zombie outbreak","Farming village","Crystal workshop"):
            with self.subTest(name=name):
                w=GenesisWorld(autonomous_minds(compile_native(name)[0]),42);w.advance(5)
                self.assertTrue(w.events)
                self.assertTrue(w.mind_summaries())
                self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
                for m in w.mind_summaries():
                    profile=w.mind_view(m["id"])
                    self.assertLessEqual(len(profile["memory"]),MAX_MEMORY)
                    self.assertLessEqual(len(profile["relations"]),MAX_RELATIONS)
                    self.assertEqual(set(profile["traits"]),set(TRAITS))


if __name__=="__main__":unittest.main()
