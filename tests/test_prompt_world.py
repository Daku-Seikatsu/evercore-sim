"""Compiler validation and real loopback HTTP transport (a fake Ollama, no model)."""
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from evercore import World, WorldStore, Scenario, RulePack, plan_world
from evercore.cli import main
from evercore.prompt_world import (
    MAX_MODEL_RESPONSE, PromptWorldError, infer_constraints, plan_world,
    read_prompt, validate_prompt, OllamaPlanner,
)

PROMPT="Create five kingdoms with 2,000 inhabitants, scarce magic and ancient ruins"

def draft():
    return {
        "world_name":"Glass Vale","lore":"A society recovering from a long drought.",
        "preset":"balanced","towns":[
            {"name":"Larch","population":25,"fertility":120,"treasury":250,"food_days":12},
            {"name":"Moss","population":30,"fertility":80,"treasury":400,"food_days":8}
        ],"drought_chance":20,"raid_chance":5,"days_per_year":365,"lore_only":["Magic"]
    }

def envelope(value):
    return json.dumps({"done":True,"message":{"content":json.dumps(value)}}).encode()

@contextmanager
def local_server(responses):
    requests=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_POST(self):
            body=self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path,json.loads(body)))
            code,headers,payload=responses[min(len(requests)-1,len(responses)-1)]
            self.send_response(code)
            for key,value in headers.items(): self.send_header(key,value)
            if "Content-Length" not in headers:
                self.send_header("Content-Length",str(len(payload)))
            self.end_headers()
            try: self.wfile.write(payload)
            except OSError: pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try: yield server.server_port,requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

class PromptWorldTests(unittest.TestCase):
    def test_offline_exact_and_deterministic(self):
        with patch("evercore.prompt_world.OllamaPlanner",side_effect=AssertionError("network")):
            p=plan_world(PROMPT,backend="offline")
            q=plan_world(PROMPT,backend="offline")
        self.assertEqual(p.to_dict(),q.to_dict())
        self.assertEqual(p.to_dict()["initial_population"],2000)
        self.assertEqual(len(p.scenario.towns),5)
        self.assertEqual(len(p.not_simulated),3)
        self.assertEqual(p.scenario.rules,RulePack.load("examples/rules/harsh-frontier.json"))

    def test_bounds_and_words(self):
        c=infer_constraints("twenty-one villages with two thousand people")
        self.assertEqual((c.settlements,c.population),(21,2000))
        self.assertEqual(infer_constraints("population of 250").population,250)
        p=plan_world("five cities with 40 people",settlements=3,population=60,backend="offline")
        self.assertEqual((len(p.scenario.towns),sum(t.population for t in p.scenario.towns)),(3,60))
        for prompt in ("1 town","33 towns","2 towns with 9 people","2 towns and 3 cities",
                       "20,00 people","2.5 towns","-5 towns","population of 10001"):
            with self.subTest(prompt=prompt),self.assertRaises(ValueError):
                plan_world(prompt,backend="offline")

    def test_validation(self):
        for prompt in ("","  ","x"*8001,"a\x00b","\ud800"):
            with self.subTest(prompt=repr(prompt)[:40]),self.assertRaises(ValueError): validate_prompt(prompt)
        for model in ("qwen3:cloud","https://example.com","../secret","x:Cloud"):
            with self.subTest(model=model),self.assertRaises(ValueError): OllamaPlanner(model)
        with self.assertRaises(ValueError): OllamaPlanner(port=65536)
        with self.assertRaises(ValueError): OllamaPlanner(timeout=301)

    def test_peaceful_preset(self):
        p=plan_world("A peaceful homestead with 10 people",backend="offline")
        self.assertEqual(p.scenario.rules,RulePack.load("examples/rules/peaceful-homestead.json"))
        self.assertEqual(p.scenario.raid_chance,0)
        self.assertEqual(len(p.scenario.towns),2)

    def test_32_settlements_max(self):
        p=plan_world("32 villages with 10,000 inhabitants",backend="offline")
        self.assertEqual(len(p.scenario.towns),32)
        self.assertEqual(sum(t.population for t in p.scenario.towns),10000)
        self.assertTrue(all(t.population>=5 for t in p.scenario.towns))
        self.assertEqual(p.scenario.max_population,10000)
        with self.assertRaisesRegex(ValueError,"budget"):
            p.create_world(1001)

    def test_replay_after_generation(self):
        p=plan_world("A harsh frontier, 3 villages and 100 people",backend="offline")
        a=p.create_world(120)
        b=World(p.scenario,p.seed); b.advance(60); b.advance(60)
        self.assertEqual(a.snapshot(),b.snapshot())
        with tempfile.TemporaryDirectory() as tmp:
            store=WorldStore(Path(tmp)/"world.db"); store.create(a)
            loaded,_,_=store.load()
            self.assertEqual(loaded.snapshot(),a.snapshot())
            loaded.advance(10); a.advance(10)
            self.assertEqual(loaded.snapshot(),a.snapshot())

    def test_loopback_chat(self):
        with local_server([(200,{},envelope(draft()))]) as (port,requests):
            p=plan_world("Make two cities with 100 people and magic",port=port,timeout=5)
        self.assertEqual(p.backend,"ollama")
        self.assertEqual(p.model,"qwen3:4b")
        self.assertEqual(sum(t.population for t in p.scenario.towns),100)
        self.assertEqual(len(requests),1)
        path,request=requests[0]
        self.assertEqual(path,"/api/chat")
        self.assertEqual(request["model"],"qwen3:4b")
        self.assertFalse(request["stream"]); self.assertFalse(request["think"])
        self.assertNotIn("tools",request)
        self.assertFalse(request["format"]["additionalProperties"])
        self.assertEqual(request["format"]["properties"]["towns"]["minItems"],2)
        self.assertTrue(any("Magic" in s for s in p.not_simulated))
        self.assertTrue(any("adjusted" in s for s in p.warnings))

    def test_unrequested_systems_are_excluded_and_rejected(self):
        raw=draft()
        raw["systems"]={"resources":[{"key":"ore","title":"Ore","initial":1,"capacity":10}],
                        "objectives":[{"key":"grow","title":"Grow","metric":"population",
                                       "resource":"ore","threshold":100}]}
        with local_server([(200,{},envelope(raw)),(200,{},envelope(draft()))]) as (port,requests):
            plan=plan_world("Two settlements with 55 people",backend="ollama",port=port)
        self.assertEqual(plan.backend,"ollama")
        self.assertIsNone(plan.scenario.systems)
        self.assertEqual(len(requests),2)
        self.assertTrue(all("systems" not in request["format"]["properties"] for _,request in requests))
        with local_server([(200,{},envelope(draft()))]) as (port,requests):
            plan=plan_world("Two settlements with custom resources",backend="ollama",port=port)
        self.assertTrue(requests[0][1]["format"]["properties"].get("systems"))
        self.assertIsNotNone(plan.scenario.systems)

    def test_retry_and_rejection(self):
        bad=draft(); bad["towns"][1]["name"]="larch"
        with local_server([(200,{},envelope(bad)),(200,{},envelope(draft()))]) as (port,requests):
            p=plan_world("Two villages",port=port,timeout=5)
        self.assertEqual(len(requests),2)
        self.assertIn("retried",p.warnings[0])

    def test_invalid_draft_types_and_keys(self):
        for key,value in (("drought_chance",True),("raid_chance",101),("preset","untrusted"),
                          ("lore","a\x00b"),("days_per_year",0),("towns",[]),("lore_only",["x"]*9),
                          ("arbitrary_code","import os")):
            d=draft(); d[key]=value
            with self.subTest(key=key),patch.object(OllamaPlanner,"draft",return_value=d) as f:
                with self.assertRaisesRegex(ValueError,"valid supported world"): plan_world("A world")
                self.assertEqual(f.call_count,2)

    def test_malformed_json(self):
        malformed=b'{"done":true,"message":{"content":"{\\"x\\":1,\\"x\\":2}"}}'
        with local_server([(200,{},malformed)]) as (port,requests):
            with self.assertRaises(ValueError): plan_world("A world",port=port,timeout=5)
        self.assertEqual(len(requests),2)

    def test_redirect_not_followed_and_auto(self):
        with local_server([(302,{"Location":"https://example.invalid/"},b"")]) as (port,requests):
            with self.assertRaisesRegex(ValueError,"HTTP 302"):
                plan_world("A world",port=port,timeout=5)
            result=plan_world("A world",port=port,timeout=5,backend="auto")
        self.assertEqual(len(requests),2)
        self.assertEqual(result.backend,"offline")
        self.assertIn("explicit auto",result.warnings[0])

    def test_size_and_tool_calls(self):
        for payload,headers in ((b"",{"Content-Length":str(MAX_MODEL_RESPONSE+1)}),
            (json.dumps({"done":True,"message":{"tool_calls":[{"function":{"name":"exec"}}],"content":"{}"}}).encode(),{})):
            with self.subTest(headers=headers),local_server([(200,headers,payload)]) as (port,requests):
                with self.assertRaises(ValueError): plan_world("A world",port=port,timeout=5)
                self.assertEqual(len(requests),1)

    def test_unavailable_explicit_and_auto(self):
        with patch("evercore.prompt_world.http.client.HTTPConnection",side_effect=AssertionError("constructor")):
            self.assertEqual(plan_world("A world",backend="offline").backend,"offline")
        with patch("evercore.prompt_world.http.client.HTTPConnection.request",side_effect=ConnectionRefusedError):
            with self.assertRaisesRegex(ValueError,"unavailable"): plan_world("A world")
            self.assertEqual(plan_world("A world",backend="auto").backend,"offline")

    def test_cli_plan_generate_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp); prompt=path/"prompt.txt"; prompt.write_text("A peaceful world, 3 towns and 80 people",encoding="utf-8")
            scenario=path/"scenario.json"; db=path/"world.db"
            def call(*args):
                out=io.StringIO(); err=io.StringIO()
                with redirect_stdout(out),redirect_stderr(err): status=main(args)
                return status,out.getvalue(),err.getvalue()
            rc,out,err=call("plan","--prompt-file",str(prompt),"--backend","offline","--scenario-out",str(scenario))
            self.assertEqual(rc,0,err)
            plan=json.loads(out)
            self.assertEqual(Scenario.load(scenario).to_dict(),Scenario.from_dict(plan["scenario"]).to_dict())
            old=scenario.read_bytes()
            self.assertEqual(call("plan","--prompt","X","--scenario-out",str(scenario))[0],1)
            self.assertEqual(scenario.read_bytes(),old)
            rc,out,err=call("generate",str(db),"--prompt-file",str(prompt),"--backend","offline","--days","30")
            self.assertEqual(rc,0,err)
            self.assertEqual(json.loads(out)["world"]["day"],30)
            self.assertEqual(WorldStore(db).load()[0].day,30)
            before=db.read_bytes()
            self.assertEqual(call("generate",str(db),"--prompt","X")[0],1)
            self.assertEqual(before,db.read_bytes())
            bad=path/"bad.db"
            self.assertEqual(call("generate",str(bad),"--prompt","33 towns","--backend","offline")[0],1)
            self.assertFalse(bad.exists())
            prompt.write_bytes(b"\xff")
            with self.assertRaises(ValueError): read_prompt(prompt)

if __name__=="__main__": unittest.main()
