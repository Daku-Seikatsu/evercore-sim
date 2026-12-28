"""Regression coverage for read-only multi-seed Genesis diagnostics."""
import copy
import io
import http.client
import re
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from evercore.genesis import GenesisWorld
from evercore.genesis_cli import main
from evercore.genesis_lab import lab, validate_lab, MAX_SEED
from evercore.genesis_planner import attr, entity, group, rule, effect
from evercore.genesis_studio import GenesisStudio
from evercore.studio import make_server


def workshop():
    return {"schema":1,"name":"Charge workshop","width":8,"height":8,"capacity":8,
            "types":[entity("source","Source",attr("charge",20,max=20)),
                     entity("receiver","Receiver",attr("charge",0,max=20))],
            "groups":[group("source",1,1,1),group("receiver",1,1,1)],
            "rules":[rule("send","Send charge","source",[effect("transfer","charge",2)],target="receiver",priority=10),
                     rule("signal","Signal","source",[effect("emit")],priority=9),
                     rule("disabled","Disabled","source",[effect("emit")],chance=0)]}


def particles(count=4, capacity=8):
    return {"schema":1,"name":"Particles","width":8,"height":8,"capacity":capacity,
            "types":[entity("particle","Particle",attr("charge"))],
            "groups":[group("particle",count,1,1)],
            "rules":[rule("vanish","Vanish","particle",[effect("remove")])]}


class GenesisLabTests(unittest.TestCase):
    def test_multi_seed_conservation_and_replay(self):
        pack=workshop();before=copy.deepcopy(pack)
        report=lab(pack,42,3,4)
        self.assertEqual(report,lab(pack,42,3,4))
        self.assertEqual(pack,before)
        self.assertEqual(report["summary"]["inactive_rules"],["disabled"])
        self.assertEqual(report["summary"]["events_without_changes_rules"],["signal"])
        self.assertEqual(report["summary"]["no_state_change_seeds"],[])
        self.assertEqual(report["rule_coverage"][0],{"rule":"send","active_seeds":3,"changing_seeds":3,"events":12,"state_changes":12})
        self.assertEqual(report["stock_pressure"][0]["split_bounds_seeds"],3)
        self.assertEqual([run["seed"] for run in report["runs"]],[42,43,44])
        for run in report["runs"]:
            w=GenesisWorld(pack,run["seed"]);w.advance(4)
            self.assertEqual(run["digest"],w.digest())
            self.assertTrue(run["exact_replay"])
            self.assertEqual(run["events"],sum(run["active_rules"].values()))
            stock=run["stocks"][0]
            self.assertEqual(stock["initial"]["total"],20)
            self.assertEqual(stock["final"]["total"],20)
            self.assertEqual(stock["net_change"],0)
            self.assertEqual(stock["final_by_type"]["source"]["total"],12)
            self.assertEqual(stock["final_by_type"]["receiver"]["total"],8)
            self.assertEqual(stock["first_split_bounds_day"],0)

    def test_collapse_capacity_and_lost_type(self):
        report=lab(particles(4,4),0,2,3)
        for key in ("half_population_seeds","extinction_seeds","capacity_seeds"):
            self.assertEqual(report["summary"][key],[0,1])
        self.assertEqual(report["summary"]["minimum_final_population"],0)
        self.assertEqual(report["stock_pressure"],[])
        self.assertEqual(report["summary"]["type_population_alerts"],[{"type":"particle","half_population_seeds":[0,1],"zero_population_seeds":[0,1]}])
        for run in report["runs"]:
            self.assertEqual(run["initial_population"],4)
            self.assertEqual(run["minimum_population"],0)
            self.assertEqual(run["peak_population"],4)
            self.assertEqual(run["minimum_population_day"],1)
            self.assertEqual(run["first_half_population_day"],1)
            self.assertEqual(run["first_extinction_day"],1)
            self.assertEqual(run["lost_initial_types"],["particle"])

    def test_type_decline_without_total_population_loss(self):
        pack=particles()
        pack["types"].append(entity("inert","Inert"))
        pack["rules"]=[rule("transform","Transform","particle",[effect("convert",type="inert")])]
        report=lab(pack,0,2,1)
        self.assertEqual(report["summary"]["half_population_seeds"],[])
        self.assertEqual(report["summary"]["type_population_alerts"][0]["zero_population_seeds"],[0,1])
        self.assertEqual(report["runs"][0]["type_population"]["particle"],
                         {"initial":4,"minimum":0,"first_half_day":1,"first_zero_day":1,"final":0})

    def test_intermittent_and_emit_only_seeds(self):
        pack=particles(1)
        pack["rules"]=[rule("pulse","Pulse","particle",[effect("emit")],chance=500)]
        report=lab(pack,0,8,1)
        observed=report["rule_coverage"][0]["active_seeds"]
        self.assertGreater(observed,0);self.assertLess(observed,8)
        self.assertEqual(report["summary"]["intermittent_rules"],["pulse"])
        self.assertEqual(report["summary"]["events_without_changes_rules"],["pulse"])
        self.assertEqual(report["summary"]["no_state_change_seeds"],list(range(8)))

    def test_dense_history_does_not_hide_early_rules(self):
        pack=particles(256,256)
        pack["rules"]=[rule("charge","Charge","particle",[effect("add","charge",1)],priority=100)]+[
            rule(f"emit_{i}","Signal","particle",[effect("emit")],priority=i) for i in range(9)]
        report=lab(pack,0,2,1)
        self.assertEqual(report["rule_coverage"][0]["state_changes"],512)
        self.assertEqual(report["rule_coverage"][0]["active_seeds"],2)
        for run in report["runs"]:
            self.assertEqual(run["events"],2560)
            self.assertEqual(run["active_rules"]["charge"],256)
            self.assertEqual(sum(run["active_rules"].values()),2560)

    def test_stock_pressure_and_fixed_range(self):
        pack=workshop()
        pack["types"][0]["attributes"][0]=attr("charge",0,max=0)
        report=lab(pack,0,2,1)
        self.assertEqual(report["stock_pressure"][0]["all_at_floor_seeds"],2)
        self.assertEqual(report["stock_pressure"][0]["all_at_ceiling_seeds"],0)
        self.assertEqual(report["stock_pressure"][0]["split_bounds_seeds"],0)
        self.assertEqual(report["runs"][0]["stocks"][0]["final"]["variable_holders"],1)
        pack["types"][1]["attributes"][0]=attr("charge",0,max=0)
        self.assertEqual(lab(pack,0,2,1)["stock_pressure"][0]["all_at_floor_seeds"],0)
        pack=workshop();pack["types"].append(entity("marker","Marker"))
        pack["groups"]=[group("marker",1,0,0)]
        report=lab(pack,0,2,1)
        self.assertEqual(report["stock_pressure"][0]["no_holders_seeds"],2)
        self.assertEqual(report["runs"][0]["stocks"][0]["first_no_holders_day"],0)

    def test_bounds_before_world_allocation(self):
        pack=workshop()
        for seed,seeds,days in [(True,3,1),(-1,3,1),(MAX_SEED,2,1),(0,1,1),(0,9,1),
                               (0,True,1),(0,2,0),(0,2,101),(0,2,True)]:
            with self.subTest(seed=seed,seeds=seeds,days=days):
                with patch("evercore.genesis_lab.GenesisWorld") as world:
                    with self.assertRaises(ValueError):lab(pack,seed,seeds,days)
                    world.assert_not_called()
        self.assertEqual(lab(pack,MAX_SEED-1,2,1)["runs"][-1]["seed"],MAX_SEED)
        with patch("evercore.genesis_lab.GenesisWorld") as world:
            with self.assertRaisesRegex(ValueError,"work budget"):
                lab(particles(1,1024),0,8,100)
            world.assert_not_called()
        malformed=copy.deepcopy(pack);malformed["rules"][0]["effects"][0]["op"]="exec"
        with self.assertRaises(ValueError):validate_lab(malformed,0,2,1)

    def test_replay_mismatch_fails_closed(self):
        different=GenesisWorld(workshop(),43)
        with patch("evercore.genesis_lab.GenesisWorld.restore",return_value=different):
            with self.assertRaisesRegex(RuntimeError,"replay mismatch"):
                lab(workshop(),42,2,1)

    def test_cli_read_only_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"pack.json";path.write_text(json.dumps(workshop()),encoding="utf-8")
            before=path.read_bytes()
            out=io.StringIO()
            with redirect_stdout(out):result=main(["lab",str(path),"--seed","7","--seeds","2","--days","1"])
            self.assertEqual(result,0)
            self.assertEqual(json.loads(out.getvalue())["first_seed"],7)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["lab",str(path),"--seeds","9"]),1)
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(list(Path(directory).iterdir()),[path])

    def test_studio_validates_and_preserves_saved_world(self):
        with tempfile.TemporaryDirectory() as directory:
            studio=GenesisStudio(Path(directory)/"world.db")
            studio.dispatch({"op":"create","pack":workshop(),"seed":42})
            before=studio.store.load()
            request={"op":"lab","pack":workshop(),"seed":42,"seeds":2,"days":1}
            for fields in ({"days":21},{"seeds":True},{"unexpected":1}):
                with self.assertRaises(ValueError):studio.dispatch({**request,**fields})
                self.assertIsNone(studio.job)
            started=threading.Event();release=threading.Event()
            def run(*args):
                started.set()
                if not release.wait(5):raise RuntimeError("Test timed out")
                return lab(*args)
            with patch("evercore.genesis_studio.lab",side_effect=run):
                try:
                    self.assertEqual(studio.dispatch(request)["job"]["status"],"pending")
                    self.assertTrue(started.wait(5))
                    with self.assertRaisesRegex(ValueError,"already running"):
                        studio.dispatch(request)
                finally:release.set()
                deadline=time.monotonic()+5
                while studio.dispatch({"op":"state"})["job"]["status"]=="pending" and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertEqual(studio.job["status"],"ready")
                self.assertEqual(studio.job["result"]["seed_count"],2)
            after=studio.store.load()
            self.assertEqual(before[1],after[1])
            self.assertEqual(before[0].digest(),after[0].digest())

    def test_http_lab_requires_token_and_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            studio=GenesisStudio(Path(directory)/"world.db")
            with make_server(studio,0,genesis=True) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                port=server.server_port;origin=f"http://127.0.0.1:{port}"
                def request(method,path,body=None,headers=None):
                    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
                    try:
                        conn.request(method,path,body,headers or {})
                        response=conn.getresponse()
                        return response.status,response.read()
                    finally:conn.close()
                try:
                    status,html=request("GET","/")
                    self.assertEqual(status,200)
                    token=re.search(rb'name="studio-token" content="([^"]+)"',html).group(1).decode()
                    headers={"Origin":origin,"X-Studio-Token":token,"Content-Type":"application/json"}
                    body=json.dumps({"op":"lab","pack":workshop(),"seed":42,"seeds":2,"days":1})
                    for invalid in ({"Origin":"https://example.com"},{"X-Studio-Token":"wrong"}):
                        status,_=request("POST","/api",body,{**headers,**invalid})
                        self.assertEqual(status,403)
                        self.assertIsNone(studio.job)
                    status,value=request("POST","/api",body,headers)
                    self.assertEqual(status,200)
                    self.assertEqual(json.loads(value)["job"]["status"],"pending")
                    deadline=time.monotonic()+5
                    while time.monotonic()<deadline:
                        status,value=request("POST","/api",'{"op":"state"}',headers)
                        self.assertEqual(status,200)
                        job=json.loads(value)["job"]
                        if job["status"]!="pending":break
                        time.sleep(.01)
                    self.assertEqual(job["status"],"ready")
                    self.assertTrue(job["result"]["exact_replay"])
                    self.assertFalse(studio.store.path.exists())
                finally:server.shutdown();thread.join()
