"""Single-user loopback World Studio. No third-party runtime dependencies."""
from dataclasses import asdict, replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import secrets
import socket
import time
import sqlite3
import threading
import webbrowser

from .prompt_world import plan_world, DEFAULT_MODEL
from .scenario import integer,Scenario
from .engine import World
from .systems import offline_systems
from .storage import WorldStore, ConflictError
from .trade import overview

ASSETS=Path(__file__).with_name("studio_assets")
MAX_BODY=16_384
SPEEDS=(0,1,5,20)
class Studio:
    def __init__(self,path):
        self.store=WorldStore(path)
        self.lock=threading.RLock()
        self.world,self.revision=None,0
        self.speed=0
        self.error=""
        self.plan_info=None
        self.generating=False
        self.narration=None
        self.narration_id=0
        if self.store.path.exists():
            self.world,self.revision,_=self.store.load()

    def state(self,track=None):
        w=self.world
        return {"world":w.summary() if w else None,"speed":self.speed,"error":self.error,"generating":self.generating,
                "revision":self.revision,"plan":self.plan_info,"trade":overview(w) if w else None,
                "events":[asdict(e) for e in reversed(w.events[-60:])] if w else [],
                "chronicle":w.chronicle(5) if w else [],
                "geography":w.geo.view(w) if w and w.geo else None,
                "adventure": w.get_adventure() if w else None,
                "systems":w.get_systems() if w else None,
                "society":w.society.view(w) if w and w.society else None,
                "tracked": self.position(track) if track is not None and w and w.geo else None}

    def position(self,aid):
        w=self.world
        integer(aid,1,len(w.agents),"agent ID")
        a=w.agents[aid]
        if not a.alive: return None
        x,y,activity=w.geo.marker(w,a)
        return {"id":a.id,"x":x,"y":y,"name":a.name,"activity":activity}

    def advance(self,days):
        if not self.world: raise ValueError("Generate a world first")
        integer(days,1,20,"days")
        if days*self.world.scenario.max_population>200_000: raise ValueError("Tick work budget exceeded")
        # Roll back in-memory state if persistence fails: reload last committed snapshot.
        try:
            previous=self.world.day
            self.world.advance(days)
            if self.world.day!=previous:self.revision=self.store.save(self.world,self.revision)
            if self.world.systems and self.world.systems.stopped(self.world):self.speed=0
        except Exception:
            self.speed=0
            self.world,self.revision,_=self.store.load()
            raise

    def generate(self,req):
        allowed={"op","prompt","backend","model","seed","trade","spatial","society","adventure","systems"}
        if set(req)-allowed: raise ValueError("Unknown generation field")
        if type(req.get("systems",False)) is not bool or type(req.get("trade",True)) is not bool or type(req.get("spatial",False)) is not bool or type(req.get("society",False)) is not bool or type(req.get("adventure",False)) is not bool: raise ValueError("feature flags must be boolean")
        with self.lock:
            if self.world or self.generating or self.store.path.exists(): raise ValueError("World already exists; use a new database path")
            self.generating=True; self.error=""
        def task():
            try:
                plan=plan_world(req.get("prompt"),backend=req.get("backend","offline"),
                    model=req.get("model",DEFAULT_MODEL),seed=req.get("seed",42),systems=req.get("systems",False))
                plan=replace(plan,scenario=replace(plan.scenario,trade_enabled=req.get("trade",True),spatial_enabled=req.get("spatial",False) or req.get("adventure",False),society_enabled=req.get("society",False),adventure_enabled=req.get("adventure",False)))
                w=plan.create_world()
                with self.lock:
                    self.revision=self.store.create(w)
                    self.world=w
                    self.plan_info=plan.to_dict()
            except (ValueError,TypeError,OSError,sqlite3.Error,ConflictError):
                with self.lock: self.error="World generation failed. Check the description, model installation and destination; or try offline mode."
            finally:
                with self.lock: self.generating=False
        threading.Thread(target=task,daemon=True).start()

    def start_narration(self,req):
        from .narrative import dialogue_context,arc_context,render
        from .prompt_world import _model_id
        if not self.world: raise ValueError("Generate a world first")
        if self.narration and self.narration["status"]=="pending": raise ValueError("Narrator is busy")
        backend=req.get("backend","offline")
        if backend not in ("offline","ollama","auto"): raise ValueError("Unknown narrator backend")
        model=req.get("model",DEFAULT_MODEL)
        if backend!="offline": _model_id(model)
        if req["op"]=="dialogue":
            packet=dialogue_context(self.world,req.get("actor"),req.get("topic","auto"),req.get("question",""))
        else:
            packet=arc_context(self.world,req.get("arc"))
        self.narration_id+=1
        job={"id":self.narration_id,"status":"pending","revision":self.revision,"day":self.world.day}
        self.narration=job
        if backend=="offline":
            self.narration={**job,"status":"ready","result":render(packet)}
        else:
            def work():
                try:
                    result=render(packet,backend,model,timeout=20)
                    outcome={**job,"status":"ready","result":result}
                except (ValueError,TypeError,OSError,RecursionError):
                    outcome={**job,"status":"error","error":"Local narration failed; try offline or auto."}
                with self.lock:
                    self.narration=outcome
            threading.Thread(target=work,daemon=True).start()
        return dict(self.narration)

    def dispatch(self,req):
        if not isinstance(req,dict) or not isinstance(req.get("op"),str): raise ValueError("Invalid request")
        op=req["op"]
        if op=="generate":
            self.generate(req)
            return {"accepted":True}
        with self.lock:
            fields={"scenario_example":set(),"scenario":set(),"validate_scenario":{"scenario"},"create_scenario":{"scenario","seed"},"arcs":{"limit","town"},"rumors":{"limit","town"},"dialogue":{"actor","topic","question","backend","model"},"narrate_arc":{"arc","backend","model"},"narration_result":{"id"},"adventure_action":{"revision","command"},"state":{"track"},"speed":{"speed"},"step":{"days"},"agents":{"after","town"},"quests":{"after","town"},"agent":{"id"},"quest":{"id"},"explain":{"id"}}
            if op not in fields or set(req)-({"op"}|fields[op]): raise ValueError("Unknown operation or field")
            if op=="state": return self.state(req.get("track"))
            if op=="scenario_example":
                from dataclasses import replace
                scenario=Scenario.demo()
                return replace(scenario,systems=offline_systems("space colony",scenario)).to_dict()
            if op=="validate_scenario":
                scenario=Scenario.from_dict(req.get("scenario"))
                return {"valid":True,"scenario":scenario.to_dict()}
            if op=="create_scenario":
                if self.world or self.generating or self.store.path.exists():raise ValueError("World already exists")
                scenario=Scenario.from_dict(req.get("scenario"))
                world=World(scenario,integer(req.get("seed",42),0,2**63-1,"seed"))
                self.revision=self.store.create(world);self.world=world
                return self.state()
            if op=="scenario":
                if not self.world:raise ValueError("Generate a world first")
                return self.world.scenario.to_dict()
            if self.world is None: raise ValueError("Generate a world first")
            if op=="arcs": return self.world.story_arcs(req.get("limit",10),req.get("town"))
            if op=="rumors": return self.world.rumors(req.get("town"),req.get("limit",12))
            if op in ("dialogue","narrate_arc"): return self.start_narration(req)
            if op=="narration_result":
                if type(req.get("id")) is not int or not self.narration or req["id"]!=self.narration["id"]: raise ValueError("Narration result unavailable")
                return dict(self.narration)
            if op=="adventure_action":
                if type(req.get("revision")) is not int or req["revision"]!=self.revision: raise ValueError("Stale world revision; refresh")
                self.speed=0
                try:
                    self.world.adventure_action(req.get("command"))
                    self.revision=self.store.save(self.world,self.revision)
                except Exception:
                    self.world,self.revision,_=self.store.load()
                    raise
                return self.state()
            if op=="speed":
                speed=req.get("speed")
                if type(speed) is not int or speed not in SPEEDS: raise ValueError("Invalid speed")
                self.speed=speed;self.error=""
                return self.state()
            if op=="step":
                self.speed=0
                self.advance(req.get("days",1));return self.state()
            if op in ("agents","quests"):
                fn=self.world.query_agents if op=="agents" else self.world.query_quests
                return fn(after=req.get("after",0),town=req.get("town"),limit=50)
            if op=="agent":
                a=self.world.get_agent(req.get("id"))
                return {"agent":a,"society":self.world.society.agent(self.world,self.world.agents[a["id"]]) if self.world.society else None,"position":self.position(a["id"]) if self.world.geo else None,"memories":[asdict(self.world.events[i-1]) for i in a["memory"]]}
            if op=="quest":
                q=self.world.get_quest(req.get("id"))
                return {"quest":q,"history":self.world.explain(q["outcome"] or q["accepted"] or q["opening"])}
            return self.world.explain(req.get("id"))

    def tick(self):
        with self.lock:
            if self.speed and self.world:
                try: self.advance(min(self.speed,max(1,200_000//self.world.scenario.max_population)))
                except (ValueError,OSError,sqlite3.Error,ConflictError):
                    self.speed=0;self.error="Simulation paused: state limit or save conflict. Restart to load the last saved world."

def make_server(studio,port=8765,*,genesis=False):
    integer(port,0,65535,"port")
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(5)
        def log_message(self,*args): pass
        def valid_host(self):
            return self.headers.get_all("Host")==[f"127.0.0.1:{self.server.server_port}"]
        def send_data(self,status,data,mime):
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.end_headers()
            self.wfile.write(data)
        def reply(self,status,data):
            self.send_data(status,json.dumps(data,ensure_ascii=True).encode(),"application/json")
        def reject(self,status,data):
            # An early rejection may leave request bytes unread. Closing a socket
            # with unread input can reset the peer on Windows before it sees the
            # 4xx response. Send and half-close first, then discard only a small,
            # time-bounded amount of pending TCP input. Never parse or dispatch it.
            self.close_connection=True
            try:
                self.reply(status,data)
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_WR)
                remaining=128*1024
                deadline=time.monotonic()+0.25
                while remaining:
                    timeout=deadline-time.monotonic()
                    if timeout<=0: break
                    self.connection.settimeout(timeout)
                    chunk=self.connection.recv(min(8192,remaining))
                    if not chunk: break
                    remaining-=len(chunk)
            except OSError:
                pass
        def do_GET(self):
            if not self.valid_host(): return self.reply(403,{"error":"Invalid host"})
            files={"/":("index.html","text/html; charset=utf-8"),"/studio.js":("studio.js","text/javascript; charset=utf-8"),"/studio.css":("studio.css","text/css; charset=utf-8")}
            if self.path not in files: return self.reply(404,{"error":"Not found"})
            file,mime=files[self.path]
            if genesis: file={"index.html":"genesis.html","studio.js":"genesis.js","studio.css":"genesis.css"}[file]
            data=(ASSETS/file).read_bytes()
            if file in ("index.html","genesis.html"): data=data.replace(b"__STUDIO_TOKEN__",token.encode())
            self.send_data(200,data,mime)
        def do_POST(self):
            origin=f"http://127.0.0.1:{self.server.server_port}"
            provided=self.headers.get_all("X-Studio-Token") or []
            if not self.valid_host() or self.headers.get_all("Origin")!=[origin] or len(provided)!=1 or not secrets.compare_digest(provided[0].encode(),token.encode()):
                return self.reject(403,{"error":"Invalid origin or token"})
            if self.path!="/api": return self.reject(404,{"error":"Not found"})
            if self.headers.get_all("Content-Type")!=["application/json"] or self.headers.get("Transfer-Encoding") is not None:
                return self.reject(415,{"error":"Expected JSON"})
            try:
                lengths=self.headers.get_all("Content-Length") or []
                if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdecimal():raise ValueError("Invalid content length")
                size=int(lengths[0])
                if not 1<=size<=(65536 if genesis else MAX_BODY): return self.reject(413,{"error":"Request too large or empty"})
                def unique(pairs):
                    out={}
                    for k,v in pairs:
                        if k in out: raise ValueError("Duplicate key")
                        out[k]=v
                    return out
                def invalid(_): raise ValueError("Non-finite number")
                raw=self.rfile.read(size)
                if len(raw)!=size:raise ValueError("Truncated body")
                req=json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)
                self.reply(200,studio.dispatch(req))
            except (ValueError,TypeError,RecursionError,UnicodeError): self.reject(400,{"error":"Invalid request or unavailable operation"})
            except (OSError,sqlite3.Error,ConflictError): self.reply(409,{"error":"Save conflict or unavailable database"})
    return HTTPServer(("127.0.0.1",port),Handler)

def launch(path,port=8765):
    studio=Studio(path)
    with make_server(studio,port) as server:
        stop=threading.Event()
        def loop():
            while not stop.wait(1): studio.tick()
        worker=threading.Thread(target=loop,daemon=True);worker.start()
        url=f"http://127.0.0.1:{server.server_port}"
        print(f"World Studio: {url} (Ctrl+C to stop)",flush=True)
        webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally: stop.set();worker.join()
