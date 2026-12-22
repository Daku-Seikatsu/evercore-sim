"""Trade conservation, schema compatibility and real loopback Studio API."""
from contextlib import contextmanager
from dataclasses import replace
import http.client
import json
from pathlib import Path
import re
import socket
import tempfile
import threading
import time
import unittest
from evercore import Scenario, World, WorldStore
from evercore.studio import Studio, make_server
from evercore.trade import tick_trade, overview

class TradeTests(unittest.TestCase):
    def world(self):
        return World(replace(Scenario.demo(),trade_enabled=True),42)

    def test_conservation_and_alliance(self):
        w=self.world()
        for day in (7,14,21):
            w.day=day
            w.towns[1].food=500;w.towns[2].food=0;w.towns[3].food=0
            before=(sum(t.food for t in w.towns.values()),sum(t.treasury for t in w.towns.values()))
            tick_trade(w,w._residents())
            self.assertEqual(before,(sum(t.food for t in w.towns.values()),sum(t.treasury for t in w.towns.values())))
        r=w.routes[0]; self.assertEqual(r.trust,30);self.assertGreater(r.volume,0)
        self.assertEqual(overview(w)["routes"][0]["stance"],"allied")
        self.assertTrue(w.events[r.last_event-1].causes)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_blockade_and_recovery(self):
        w=self.world();a=w.towns[1];a.threat=10
        a.threat_event=w._emit("road_raid",1,summary="Road danger")
        for d in (7,14,21):
            w.day=d; tick_trade(w,w._residents())
        self.assertEqual(w.routes[0].trust,-30)
        self.assertEqual(w.routes[0].volume,0)
        self.assertTrue(overview(w)["routes"][0]["blocked"])
        a.threat=0;w.day=28;tick_trade(w,w._residents())
        self.assertEqual(w.routes[0].trust,-25)
        self.assertEqual(w.digest(),World.restore(w.snapshot()).digest())

    def test_replay_and_schema(self):
        w=self.world();w.advance(365)
        b=self.world();b.advance(180);b=World.restore(b.snapshot());b.advance(185)
        self.assertEqual(w.digest(),b.digest());self.assertEqual(w.snapshot()["schema"],3)
        legacy=World();legacy.advance(30)
        self.assertEqual(legacy.snapshot()["schema"],2)
        self.assertNotIn("trade_enabled",legacy.snapshot()["scenario"])
        self.assertNotIn("routes",legacy.snapshot())
        self.assertEqual(legacy.digest(),World.restore(legacy.snapshot()).digest())
        for changes in ({"trust":101},{"a":2},{"last_event":1},{"volume":-1}):
            raw=w.snapshot();raw["routes"][0].update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError): World.restore(raw)

@contextmanager
def server(studio):
    http=make_server(studio,0)
    thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
    try: yield http.server_port
    finally: http.shutdown();http.server_close();thread.join()

def request(port,method,path="/api",body=None,headers=None):
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
    try:
        c.request(method,path,body=body,headers=headers or {})
        with c.getresponse() as r: return r.status,dict(r.getheaders()),r.read()
    finally: c.close()

class StudioTests(unittest.TestCase):
    def test_reject_ambiguous_http_headers_and_framing(self):
        with tempfile.TemporaryDirectory() as tmp:
            studio=Studio(Path(tmp)/"world.db")
            with server(studio) as port:
                _,_,html=request(port,"GET","/")
                token=re.search(rb'name="studio-token" content="([^"]+)"',html).group(1).decode()
                origin=f"http://127.0.0.1:{port}"
                body=b'{"op":"state"}'
                base=[("Host",f"127.0.0.1:{port}"),("Origin",origin),("X-Studio-Token",token),
                      ("Content-Type","application/json"),("Content-Length",str(len(body)))]
                def send(headers,payload=body):
                    c=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
                    try:
                        c.putrequest("POST","/api",skip_host=True)
                        for name,value in headers:c.putheader(name,value)
                        c.endheaders(payload)
                        with c.getresponse() as response:return response.status
                    finally:c.close()
                self.assertEqual(send(base),200)
                for header,value,expected in (
                    ("Host","other.invalid",403),("Origin","https://other.invalid",403),
                    ("X-Studio-Token","bad",403),("Content-Type","text/plain",415),
                    ("Transfer-Encoding","",415),("Content-Length",str(len(body)),400),
                ):
                    # Malformed headers alone must be rejected; don't race the early
                    # server close by sending an unread body on Windows TCP.
                    with self.subTest(header=header):self.assertEqual(send(base+[(header,value)],b""),expected)
                bad_lengths=("+14","1_4","", " 14 ")
                for length in bad_lengths:
                    # HTTP header readers can strip leading whitespace but not trailing whitespace.
                    with self.subTest(length=length):
                        headers=[(k,v) for k,v in base if k!="Content-Length"]+[("Content-Length",length)]
                        self.assertEqual(send(headers,b""),400)
                self.assertEqual(studio.revision,0)
                self.assertIsNone(studio.world)
                self.assertEqual(send(base),200)
                # A valid JSON mutation in a truncated HTTP body must not execute.
                studio.dispatch({"op":"create_scenario","scenario":Scenario.demo().to_dict(),"seed":42})
                mutation=b'{"op":"step","days":1}'
                headers=[(k,v) for k,v in base if k!="Content-Length"]
                headers.append(("Content-Length",str(len(mutation)+1)))
                raw=("POST /api HTTP/1.0\r\n"+"".join(f"{k}: {v}\r\n" for k,v in headers)+"\r\n").encode()+mutation
                with socket.create_connection(("127.0.0.1",port),timeout=5) as c:
                    c.sendall(raw)
                    c.shutdown(socket.SHUT_WR)
                    with c.makefile("rb") as response:
                        self.assertEqual(response.readline().split()[1],b"400")
                self.assertEqual(studio.world.day,0)
                self.assertEqual(studio.revision,1)
                self.assertEqual(send(base),200)

    def test_live_http_workflow_and_security(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"world.db";s=Studio(path)
            with server(s) as port:
                code,h,body=request(port,"GET","/")
                self.assertEqual(code,200);self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
                token=re.search(rb'name="studio-token" content="([^"]+)"',body).group(1).decode()
                self.assertEqual(request(port,"GET","/studio.js")[0],200)
                self.assertEqual(request(port,"GET","/studio.css")[0],200)
                self.assertEqual(request(port,"GET","/../studio.py")[0],404)
                self.assertEqual(request(port,"GET","/",headers={"Host":"evil.example"})[0],403)
                auth={"Origin":f"http://127.0.0.1:{port}","X-Studio-Token":token,"Content-Type":"application/json"}
                def post(op,**kwargs):
                    rc,_,raw=request(port,"POST",body=json.dumps({"op":op,**kwargs}),headers=auth)
                    return rc,json.loads(raw)
                self.assertEqual(request(port,"POST",body='{"op":"state"}')[0],403)
                self.assertEqual(request(port,"POST",body='{"op":"state"}',headers={**auth,"Origin":"https://evil.example"})[0],403)
                self.assertEqual(request(port,"POST",body='{"op":"state"}',headers={**auth,"X-Studio-Token":"bad"})[0],403)
                self.assertEqual(request(port,"POST",body=b"x"*17000,headers=auth)[0],413)
                self.assertEqual(request(port,"POST",body='{"op":"state","op":"step"}',headers=auth)[0],400)
                self.assertEqual(post("state")[1]["world"],None)
                self.assertEqual(post("generate",prompt="3 towns with 90 inhabitants",backend="offline",trade=True,spatial=True,society=True)[0],200)
                for _ in range(100):
                    current=post("state")[1]
                    if current["world"]: break
                    time.sleep(.02)
                self.assertEqual(current["world"]["population"],90);self.assertTrue(current["trade"]["enabled"]);self.assertIsNotNone(current["geography"]);self.assertIsNotNone(current["society"])
                self.assertEqual(post("generate",prompt="another world")[0],400)
                self.assertEqual(post("speed",speed=True)[0],400)
                self.assertEqual(post("step",days=21)[0],400)
                self.assertEqual(post("step",days=1)[1]["world"]["day"],1)
                self.assertEqual(post("speed",speed=5)[0],200);s.tick()
                self.assertEqual(post("speed",speed=0)[1]["world"]["day"],6)
                records=post("agents",town=1)[1]["items"]
                self.assertTrue(records);self.assertEqual(post("agent",id=records[0]["id"])[0],200)
                self.assertEqual(post("quests")[0],200);self.assertEqual(post("explain",id=1)[0],200)
                self.assertEqual(post("agent",id=999999)[0],400)
                self.assertEqual(post("state",path="anything")[0],400)
            self.assertEqual(WorldStore(path).load()[0].day,6)
            self.assertEqual(Studio(path).world.digest(),s.world.digest())

    def test_stale_writer_pauses_and_reloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"world.db";store=WorldStore(path);store.create(World())
            s=Studio(path);w,rev,_=store.load();w.advance(3);store.save(w,rev)
            s.speed=1;s.tick()
            self.assertEqual(s.speed,0);self.assertTrue(s.error)
            self.assertEqual(s.world.day,3)

if __name__=="__main__": unittest.main()
