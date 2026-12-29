"""Living Agents acceptance: real event evidence, replay and bounded schedules."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evercore.genesis import GenesisWorld, living_agents, living_clock, validate, interaction_work
from evercore.genesis_planner import entity, attr, group, rule, effect
from evercore.genesis_native import compile_native
from evercore.genesis_studio import GenesisStudio


def encounter():
    return {"schema":1,"name":"Fictional encounter","width":8,"height":8,"capacity":8,
            "types":[entity("guard","Guard",attr("health",50),attr("charge",10)),
                     entity("visitor","Visitor",attr("health",5),attr("charge",0))],
            "groups":[group("guard",1,2,2),group("visitor",1,3,2)],
            "rules":[rule("hit","Abstract hit","guard",[effect("add","health",-8,side="target")],target="visitor",radius=1),
                     rule("talk","Talk","guard",[effect("emit")],target="visitor",radius=1),
                     rule("aid","Help","guard",[effect("add","health",3,side="target")],target="visitor",radius=1),
                     rule("give","Transfer charge","guard",[effect("transfer","charge",2)],target="visitor",radius=1)]}


class LivingAgentsTests(unittest.TestCase):
    def test_actual_hit_conversation_aid_and_conserved_stock(self):
        base=encounter();original=deepcopy(base);p=living_agents(base)
        self.assertEqual(base,original)
        w=GenesisWorld(p,42)
        self.assertEqual(w.recent_activities(),[])
        w.advance_hours()
        self.assertEqual(w.entities[2]["attrs"]["health"],0)
        hit=w.recent_activities()[-1]
        self.assertEqual((hit["kind"],hit["amount"],hit["hour"]),("combat",5,1))
        self.assertEqual((hit["source"]["x"],hit["destination"]["x"]),(2,3))
        self.assertEqual(hit["actor"]["id"],1)
        w.advance_hours()
        talk=w.recent_activities()[-1]
        self.assertEqual((talk["kind"],talk["hour"]),("conversation",2))
        self.assertEqual([line["speaker"] for line in talk["dialogue"]],[1,2])
        self.assertIn("50",talk["dialogue"][0]["text"])
        self.assertIn("0",talk["dialogue"][1]["text"])
        self.assertEqual(w.events[-1]["changes"],[])
        w.advance_hours()
        self.assertEqual(w.recent_activities()[-1]["kind"],"aid")
        self.assertEqual(w.entities[2]["attrs"]["health"],3)
        w.advance_hours(20)
        self.assertEqual([e["attrs"]["charge"] for e in w.entities.values()],[10,0])
        w.advance_hours()
        self.assertEqual([e["attrs"]["charge"] for e in w.entities.values()],[8,2])
        self.assertEqual(w.recent_activities()[-1]["kind"],"exchange")
        self.assertEqual(sum(e["attrs"]["charge"] for e in w.entities.values()),10)
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())

    def test_contact_memory_is_retained_bounded_and_read_only(self):
        w=GenesisWorld(living_agents(encounter()),42)
        w.advance_hours(2)
        first=w.recent_activities(1)[0]
        self.assertEqual(first["contact"],{"combat":1})
        self.assertIn("Prior recorded combat: 1",first["dialogue"][0]["text"])
        w.advance_hours(4)
        second=w.recent_activities(1)[0]
        self.assertEqual(second["kind"],"conversation")
        self.assertEqual(second["contact"],{"combat":2,"conversation":1,"aid":1})
        self.assertIn("charge: 10",second["dialogue"][0]["text"])
        self.assertIn("recorded chat 2",second["dialogue"][1]["text"])
        digest=w.digest()
        second["contact"]["conversation"]=999
        self.assertEqual(w.recent_activities(1)[0]["contact"]["conversation"],1)
        self.assertEqual(w.digest(),digest)
        self.assertEqual(GenesisWorld.restore(w.snapshot()).recent_activities(),w.recent_activities())
        # Retained history is the only source of memory: dropped events cannot
        # become fabricated prior contacts. Limit the journal for this boundary test.
        with patch("evercore.genesis.MAX_EVENTS",8):
            small=GenesisWorld(living_agents(encounter()),42);small.advance_hours(26)
            self.assertEqual(len(small.events),8)
            prior=[e for e in small.events[:-1] if e["rule"]=="talk"]
            latest=small.recent_activities(1)[0]
            self.assertEqual(latest["kind"],"conversation")
            self.assertEqual(latest["contact"].get("conversation",0),len(prior))
            self.assertLessEqual(sum(latest["contact"].values()),7)
            self.assertEqual(GenesisWorld.restore(small.snapshot()).recent_activities(),small.recent_activities())

    def test_contact_is_pair_specific_and_direction_independent(self):
        p=encounter()
        p["types"].append(entity("neighbor","Neighbor",attr("health",100)))
        p["groups"].append(group("neighbor",1,2,3))
        p["rules"]=[rule("greet","Greet visitor","guard",[effect("emit")],target="visitor",radius=1,priority=3),
                    rule("return","Return greeting","visitor",[effect("emit")],target="guard",radius=1,priority=2),
                    rule("neighbor","Greet neighbor","guard",[effect("emit")],target="neighbor",radius=1,priority=1)]
        w=GenesisWorld(living_agents(p));w.advance_hours(2)
        a,b,c=w.recent_activities()
        self.assertEqual((a["contact"],b["contact"],c["contact"]),({},{"conversation":1},{}))
        self.assertEqual([a["actor"]["id"],b["actor"]["id"],c["target"]["id"]],[1,2,3])

    def test_invalid_tags_and_acceleration(self):
        base=living_agents(encounter())
        for change in (lambda p:p["activities"][0].update(kind="conversation"),
                       lambda p:p["activities"][0].update(rule="missing"),
                       lambda p:p["activities"][0].update(hours=True),
                       lambda p:p["activities"][0].update(start=24),
                       lambda p:p["activities"][-1].update(hours=1),
                       lambda p:p["activities"].append(deepcopy(p["activities"][0])),
                       lambda p:p["clock"]["daily"].append({"rule":"hit","hour":2})):
            p=deepcopy(base);change(p)
            with self.assertRaises(ValueError):validate(p)
        p=encounter()
        p["rules"][0]["effects"].append(effect("add","charge",-1))
        upgraded=living_agents(p)
        self.assertNotIn("hit",{a["rule"] for a in upgraded["activities"]})
        self.assertGreater(interaction_work(base),interaction_work(living_clock(encounter())))
        with self.assertRaises(ValueError):living_agents(base)

    def test_reject_forged_interaction_evidence(self):
        w=GenesisWorld(living_agents(encounter()));w.advance_hours(3)
        for change in (lambda s:s["events"][0].update(participants=None),
                       lambda s:s["events"][0]["participants"]["actor"].update(id=2),
                       lambda s:s["events"][0]["participants"]["target"].update(x=7),
                       lambda s:s["events"][0].update(changes=[]),
                       lambda s:s["events"][1]["participants"]["actor"].update(type="visitor")):
            snap=w.snapshot();change(snap)
            with self.assertRaises(ValueError):GenesisWorld.restore(snap)

    def test_replay_and_midday_reload(self):
        p=living_agents(encounter())
        a=GenesisWorld(p,42);a.advance(2)
        b=GenesisWorld(p,42);b.advance_hours(7)
        b=GenesisWorld.restore(b.snapshot())
        for _ in range(41):b.advance_hours()
        self.assertEqual(a.digest(),b.digest())
        self.assertEqual(a.recent_activities(),b.recent_activities())
        self.assertEqual(a.snapshot()["format"],"evercore-genesis-3")
        old=GenesisWorld(living_clock(encounter()));old.advance()
        self.assertEqual(old.snapshot()["format"],"evercore-genesis-2")
        self.assertNotIn("participants",old.events[0])
        self.assertEqual(old.recent_activities(),[])
        self.assertEqual(old.digest(),GenesisWorld.restore(old.snapshot()).digest())

    def test_studio_observations_no_raw_evidence_or_model(self):
        with tempfile.TemporaryDirectory() as directory,patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
            studio=GenesisStudio(Path(directory)/"agents.db")
            pack=studio.dispatch({"op":"living_agents","pack":encounter(),"hours":2})["pack"]
            state=studio.dispatch({"op":"create","pack":pack,"seed":42})
            self.assertEqual(state["world"]["activities"],[])
            for _ in range(3):
                state=studio.dispatch({"op":"step_hour","revision":state["revision"]})
            self.assertEqual([a["kind"] for a in state["world"]["activities"]],["combat","conversation","aid"])
            self.assertTrue(all("participants" not in e and "changes" not in e for e in state["world"]["events"]))
            self.assertEqual(GenesisStudio(studio.store.path).state()["world"]["activities"],state["world"]["activities"])

    def test_native_genres_have_real_specific_events(self):
        for name,expected in (("World War VI",{"combat","conversation","recovery"}),
                              ("Zombie outbreak",{"combat","conversion","conversation"}),
                              ("Farming village",{"conversation","exchange","production"}),
                              ("Crystal workshop",{"exchange"})):
            with self.subTest(name=name):
                pack=living_agents(compile_native(name)[0])
                w=GenesisWorld(pack,42);seen=set()
                initial_charge=sum(e["attrs"].get("charge",0) for e in w.entities.values())
                for _ in range(5):
                    w.advance()
                    seen.update(a["kind"] for a in w.recent_activities(60))
                self.assertTrue(expected<=seen,(name,seen))
                self.assertLessEqual(len(w.recent_activities()),32)
                self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
                if name=="Crystal workshop":
                    self.assertEqual(sum(e["attrs"]["charge"] for e in w.entities.values()),initial_charge)


if __name__=="__main__":
    unittest.main()
