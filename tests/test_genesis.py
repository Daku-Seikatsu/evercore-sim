import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from evercore.genesis import GenesisWorld, validate, MAX_EVENTS
from evercore.genesis_planner import (apocalypse,farming,offline,plan,trial,balance,attr,entity,group,rule,effect,condition)
from evercore.genesis_store import GenesisStore
from evercore.genesis_studio import GenesisStudio
from evercore.storage import ConflictError

def novel():
    # Entirely new identifiers, domain, and interaction. No setting dispatch.
    return {"schema":1,"name":"Crystal workshop","width":8,"height":8,"capacity":16,
            "types":[entity("weaver","Weaver",attr("charge",0)),entity("crystal","Crystal",attr("charge",20)),
                     entity("lantern","Lantern",attr("charge",0))],
            "groups":[group("weaver",1,1,1),group("crystal",1,1,1),group("lantern",1,1,1)],
            "rules":[rule("absorb","Gather charge","weaver",[effect("transfer","charge",4,side="target")],target="crystal",priority=20),
                     rule("illuminate","Light lantern","weaver",[effect("transfer","charge",2)],target="lantern",priority=10)]}

def busy_lights():
    # Fits the model schema and sandbox budget, but generates 2,560 events/day.
    # The first (and only state-changing) rule is entirely pruned from the journal.
    return {"schema":1,"name":"Festival lights","width":8,"height":8,"capacity":256,
            "types":[entity("light","Light",attr("charge",0))],
            "groups":[group("light",256,1,1)],
            "rules":[rule("charge","Charge light","light",[effect("add","charge",1)],priority=100)]+
                    [rule(f"emit_{i}",f"Festival signal {i}","light",[effect("emit")],priority=i)
                     for i in range(9)]+
                    [rule("no_change","No change","light",[effect("add","charge",0)],priority=99),
                     rule("disabled","Disabled signal","light",[effect("emit")],priority=98,chance=0)]}

class GenesisTests(unittest.TestCase):
    def test_trial_counts_activity_beyond_retained_history(self):
        p=busy_lights()
        r=trial(p,42,2)
        self.assertEqual(r["active_rules"],{rule["id"]:512 for rule in p["rules"]
                                            if rule["id"] not in ("no_change","disabled")})
        self.assertEqual(r["state_changes"],{"charge":512})
        self.assertEqual(r["inactive_rules"],["no_change","disabled"])
        self.assertEqual(sum(r["active_rules"].values()),r["final"]["events"])
        self.assertTrue(r["exact_replay"])
        w=GenesisWorld(p);w.advance(2)
        self.assertEqual(len(w.events),MAX_EVENTS)
        self.assertEqual(r["final"]["digest"],w.digest())
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
        self.assertTrue(all(e["attrs"]["charge"]==2 for e in w.entities.values()))

    def test_model_accepts_active_pack_even_when_journal_trims(self):
        p=busy_lights()
        with patch("evercore.genesis_planner.OllamaPlanner._chat",return_value=p) as chat:
            result=plan("Festival lights charge and emit signals",seed=42)
            self.assertEqual(result["backend"],"ollama")
            self.assertEqual(result["pack"],p)
            self.assertEqual(chat.call_count,1)

    def test_model_rejects_emit_only_pack_even_when_journal_trims(self):
        p=busy_lights();p["rules"]=p["rules"][1:]
        with patch("evercore.genesis_planner.OllamaPlanner._chat",return_value=p) as chat:
            with self.assertRaisesRegex(ValueError,"No observable state changes"):
                plan("Festival lights emit signals",seed=42)
            self.assertEqual(chat.call_count,2)

    def test_activity_is_batch_scoped_detached_and_atomic(self):
        w=GenesisWorld(novel())
        empty={"active_rules":{},"state_changes":{}}
        self.assertEqual(w.last_activity,empty)
        w.advance(2)
        expected={"active_rules":{"absorb":2,"illuminate":2},
                  "state_changes":{"absorb":2,"illuminate":2}}
        self.assertEqual(w.last_activity,expected)
        w.last_activity["active_rules"].clear()
        self.assertEqual(w.last_activity,expected)
        digest=w.digest()
        restored=GenesisWorld.restore(w.snapshot())
        self.assertEqual(restored.last_activity,empty)
        self.assertEqual(restored.digest(),digest)
        original=w._apply
        def fail_after_event(*args):
            original(*args)
            raise RuntimeError("failure after event")
        with patch.object(w,"_apply",side_effect=fail_after_event):
            with self.assertRaises(RuntimeError):w.advance()
        self.assertEqual(w.digest(),digest)
        self.assertEqual(w.last_activity,expected)
        w.advance();restored.advance()
        self.assertEqual(w.digest(),restored.digest())
        self.assertEqual(w.last_activity,restored.last_activity)
        self.assertEqual(w.last_activity["active_rules"],{"absorb":1,"illuminate":1})

    def test_novel_mechanics_conservation(self):
        w=GenesisWorld(novel());w.advance(4)
        self.assertEqual([e["attrs"]["charge"] for e in w.entities.values()],[8,4,8])
        self.assertEqual(sum(e["attrs"]["charge"] for e in w.entities.values()),20)
        self.assertTrue(all(p<e["id"] for e in w.events for p in e["parents"]))
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
    def test_apocalypse_real_interaction(self):
        w=GenesisWorld(apocalypse(),42);initial=w.summary()
        for _ in range(15):w.advance()
        self.assertGreater(w.summary()["counts"]["zombie"],initial["counts"]["zombie"])
        events={e["rule"] for e in w.events}
        self.assertTrue({"zombie_contact","incubate","transform","follow_horde","scavenge"}<=events)
        restored=GenesisWorld.restore(w.snapshot())
        for _ in range(5):w.advance();restored.advance()
        self.assertEqual(w.digest(),restored.digest())
    def test_farming_distinct_domain(self):
        r=trial(farming(),42,12)
        self.assertTrue(r["exact_replay"]);self.assertIn("ripen",r["active_rules"])
        self.assertIn("harvest",r["active_rules"]);self.assertNotIn("zombie_contact",r["active_rules"])
    def test_invalid_packs(self):
        for mutate in (
            lambda p:p["rules"][0]["effects"][0].update(op="eval"),
            lambda p:p["rules"][0]["effects"][0].update(attr="missing"),
            lambda p:p["rules"][0].update(target=""),
            lambda p:p["rules"][0].update(chance=True),
            lambda p:p["groups"][0].update(x=9),
            lambda p:p["types"][0]["attributes"][0].update(default=101),
            lambda p:p["rules"][0].update(extra="script"),
            lambda p:p["rules"][0].update(conditions=[condition("missing",0)]),
            lambda p:p["types"].append(p["types"][0]),
            lambda p:p["rules"][0]["effects"].insert(0,effect("remove")),
            lambda p:p["groups"][0].update(count=17),
        ):
            p=novel();mutate(p)
            with self.subTest(p=p):
                with self.assertRaises(ValueError):validate(p)
    def test_balance_and_input_isolation(self):
        p=novel();before=copy.deepcopy(p)
        r=balance(p,"illuminate","lantern",1,days=2)
        self.assertEqual(p,before);self.assertEqual(len(r["candidates"]),5)
        w=GenesisWorld(p);p["types"].clear();self.assertEqual(len(w.spec["types"]),3)
        snapshot=w.snapshot();snapshot["entities"].clear();self.assertEqual(len(w.entities),3)
    def test_model_contract_and_no_silent_fallback(self):
        with patch("evercore.genesis_planner.OllamaPlanner._chat",return_value=novel()) as chat:
            result=plan("Crystal weavers",seed=4)
            self.assertEqual(result["backend"],"ollama")
            self.assertEqual(result["pack"],novel())
            self.assertIn("format",json.loads(chat.call_args.args[0]))
        with patch("evercore.genesis_planner.OllamaPlanner._chat",side_effect=[{"bad":1},novel()]) as chat:
            self.assertEqual(plan("Crystal weavers")["pack"],novel())
            correction=json.loads(json.loads(chat.call_args.args[0])["messages"][1]["content"])
            self.assertIn("Invalid mechanics pack fields",correction["correction"])
        with patch("evercore.genesis_planner.OllamaPlanner._chat",return_value={"bad":1}) as chat:
            with self.assertRaises(ValueError):plan("Zombie world")
            self.assertEqual(chat.call_count,2)
            self.assertEqual(plan("Zombie world",backend="auto")["backend"],"offline")
        with self.assertRaises(ValueError):offline("space civilization")
    def test_capacity_and_event_bounds(self):
        p=novel();p["capacity"]=4
        p["rules"]=[rule("spawn","Create lantern","weaver",[effect("spawn",type="lantern")],priority=20),
                    rule("emit","Weave","weaver",[effect("emit")],priority=10)]
        w=GenesisWorld(p)
        for _ in range(MAX_EVENTS+5):w._day()
        self.assertEqual(len(w.entities),4);self.assertEqual(len(w.events),MAX_EVENTS)
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
    def test_batch_rollback_and_invalid_restore(self):
        w=GenesisWorld(novel());before=w.digest()
        with patch.object(w,"_apply",side_effect=RuntimeError("failure")):
            with self.assertRaises(RuntimeError):w.advance()
        self.assertEqual(w.digest(),before)
        w.advance()
        snap=w.snapshot();snap["events"][0]["parents"]=[snap["events"][0]["id"]]
        with self.assertRaises(ValueError):GenesisWorld.restore(snap)
        snap=w.snapshot();snap["entities"][0]["attrs"]["charge"]=999
        with self.assertRaises(ValueError):GenesisWorld.restore(snap)
    def test_store_and_studio(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"world.db";store=GenesisStore(db)
            w=GenesisWorld(novel());rev=store.create(w)
            with self.assertRaises(FileExistsError):store.create(w)
            w.advance();new_rev=store.save(w,rev)
            with self.assertRaises(ConflictError):store.save(w,rev)
            self.assertEqual(store.load()[0].digest(),w.digest())
            backup=Path(d)/"backup.db";store.backup(backup)
            self.assertEqual(GenesisStore(backup).load()[0].digest(),w.digest())
            s=GenesisStudio(db)
            out=s.dispatch({"op":"step","revision":new_rev,"days":1})
            self.assertEqual(out["world"]["summary"]["day"],2)
            with self.assertRaises(ConflictError):s.dispatch({"op":"step","revision":new_rev,"days":1})
            with self.assertRaises(ValueError):s.dispatch({"op":"step","revision":out["revision"],"days":True})
            self.assertEqual(store.load()[0].day,2)
    def test_model_unknown_target_rejected(self):
        p=novel();p["rules"][0]["target"]="unknown"
        with self.assertRaises(ValueError):validate(p)
    def test_http_origin_token_and_strict_json(self):
        import http.client,re,threading
        from evercore.studio import make_server
        with tempfile.TemporaryDirectory() as d:
            s=GenesisStudio(Path(d)/"world.db")
            with make_server(s,0,genesis=True) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                port=server.server_port;origin=f"http://127.0.0.1:{port}"
                try:
                    def request(method,path,body=None,headers=None):
                        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
                        try:
                            conn.request(method,path,body,headers or {})
                            response=conn.getresponse()
                            return response.status,response.read()
                        finally:conn.close()
                    status,html=request("GET","/")
                    self.assertEqual(status,200);self.assertIn(b"GENESIS",html)
                    token=re.search(rb'name="studio-token" content="([^"]+)"',html).group(1).decode()
                    headers={"Origin":origin,"X-Studio-Token":token,"Content-Type":"application/json"}
                    status,_=request("POST","/api",'{"op":"state"}',headers);self.assertEqual(status,200)
                    status,_=request("POST","/api",'{"op":"state"}',{**headers,"Origin":"https://example.com"});self.assertEqual(status,403)
                    # Repeated complete unauthorized POSTs must deliver the 403
                    # response, not reset the TCP connection before delivery.
                    for _ in range(12):
                        status,_=request("POST","/api",'{"op":"state"}',{**headers,"X-Studio-Token":"wrong"});self.assertEqual(status,403)
                    status,_=request("POST","/api",'{"op":"state","op":"create"}',headers);self.assertEqual(status,400)
                    status,_=request("POST","/api",'{"op":"state","extra":NaN}',headers);self.assertEqual(status,400)
                    status,_=request("GET","/../genesis.py");self.assertEqual(status,404)
                    self.assertIsNone(s.world)
                finally:server.shutdown();thread.join()
    def test_map_seed_is_lossless_on_replay_and_restoring_existing_world(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/"visual.db";seed=2**63-1
            studio=GenesisStudio(db)
            created=studio.dispatch({"op":"create","pack":novel(),"seed":seed})
            self.assertEqual(created["world"]["map_seed"],str(seed))
            before=studio.world.digest()
            self.assertEqual(studio.dispatch({"op":"state"})["world"]["map_seed"],str(seed))
            self.assertEqual(studio.world.digest(),before)
            stepped=studio.dispatch({"op":"step","revision":created["revision"],"days":1})
            self.assertEqual(stepped["world"]["map_seed"],str(seed))
            restored=GenesisStudio(db)
            self.assertEqual(restored.state()["world"]["map_seed"],str(seed))
            self.assertEqual(restored.world.digest(),studio.world.digest())

    def test_store_mismatched_pack_and_corruption(self):
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            store=GenesisStore(Path(d)/"world.db")
            rev=store.create(GenesisWorld(novel()))
            with self.assertRaises(ConflictError):store.save(GenesisWorld(farming()),rev)
            with closing(sqlite3.connect(store.path)) as db,db:
                db.execute("UPDATE genesis SET payload='{}'")
            with self.assertRaises(ValueError):store.load()
