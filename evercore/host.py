"""Authenticated single-writer loopback integration service (preview)."""
import json,os,secrets,threading,time,sqlite3
from collections import deque
from http.server import BaseHTTPRequestHandler,HTTPServer
from .journal import JournalStore,MUTATIONS,MAX_COMMAND
from .protocol import dispatch
from .storage import ConflictError
from .scenario import integer

READS=frozenset(("status","systems","adventure","agents","quests","agent","quest","events","explain","chronicle","arcs","rumors","dialogue","narrate_arc","rules","society","social_agent"))
API_VERSION=1

class Host:
    def __init__(self,store):
        self.store=store;self.world,self.revision=store.load();self.lock=threading.RLock()
        self.last_error="";self.commands=0;self.started=time.monotonic()
    def query(self,request):
        if not isinstance(request,dict) or not isinstance(request.get("op"),str) or request["op"] not in READS:raise ValueError("Unknown query")
        with self.lock:return {"version":API_VERSION,"revision":self.revision,"result":dispatch(self.world,request)}
    def mutate(self,revision,request):
        with self.lock:
            if type(revision) is not int or revision!=self.revision:raise ConflictError("Stale revision")
            try:
                result,self.revision=self.store.append(self.world,self.revision,request)
                self.commands+=1
                return {"version":API_VERSION,"revision":self.revision,"result":result}
            except Exception:
                self.world,self.revision=self.store.load()
                raise
    def health(self):
        with self.lock:return {"version":API_VERSION,"revision":self.revision,"day":self.world.day,"commands":self.commands,"uptime_seconds":int(time.monotonic()-self.started),"error":self.last_error}

def make_server(host,token,port=8766,*,read_token=None,requests_per_minute=120):
    integer(port,0,65535,"port");integer(requests_per_minute,1,3600,"request rate")
    def valid_token(value):return isinstance(value,str) and 32<=len(value)<=256 and value.isascii() and value.isalnum()
    if not valid_token(token) or (read_token is not None and (not valid_token(read_token) or secrets.compare_digest(token,read_token))):raise ValueError("Host tokens must be distinct 32–256 ASCII alphanumeric characters")
    buckets={role:deque() for role in ('writer','reader')}
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(5)
        def log_message(self,*args):pass
        def reply(self,status,payload):
            data=json.dumps(payload,ensure_ascii=True,allow_nan=False).encode()
            if len(data)>16*1024*1024:status,data=413,b'{"error":"Response too large"}'
            self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(data)
        def authorized(self):
            if self.headers.get_all("Host")!=[f"127.0.0.1:{self.server.server_port}"] or self.headers.get("Origin") is not None:return None
            values=self.headers.get_all("Authorization") or []
            if len(values)!=1:return None
            value=values[0].encode()
            if secrets.compare_digest(value,("Bearer "+token).encode()):return "writer"
            if read_token is not None and secrets.compare_digest(value,("Bearer "+read_token).encode()):return "reader"
            return None
        def permit(self,write=False):
            role=self.authorized()
            if not role or (write and role!="writer"):
                self.reply(403,{"error":"Forbidden"});return False
            q=buckets[role];now=time.monotonic()
            while q and now-q[0]>=60:q.popleft()
            if len(q)>=requests_per_minute:
                self.reply(429,{"error":"Request rate exceeded"});return False
            q.append(now);return True
        def do_GET(self):
            if not self.permit():return
            if self.path!="/v1/health":return self.reply(404,{"error":"Not found"})
            self.reply(200,host.health())
        def do_POST(self):
            if not self.permit(write=self.path=="/v1/command"):return
            if self.path not in ("/v1/query","/v1/command"):return self.reply(404,{"error":"Not found"})
            if self.headers.get("Transfer-Encoding") is not None or self.headers.get_all("Content-Type")!=["application/json"]:return self.reply(415,{"error":"Expected JSON"})
            try:
                lengths=self.headers.get_all("Content-Length") or []
                if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdecimal():raise ValueError("Invalid content length")
                size=int(lengths[0])
                if not 1<=size<=MAX_COMMAND:return self.reply(413,{"error":"Invalid request size"})
                def unique(pairs):
                    d={}
                    for k,v in pairs:
                        if k in d:raise ValueError("duplicate key")
                        d[k]=v
                    return d
                def invalid(_):raise ValueError("nonfinite")
                raw=self.rfile.read(size)
                if len(raw)!=size:raise ValueError("Truncated body")
                body=json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)
                if self.path=="/v1/query":result=host.query(body)
                else:
                    if not isinstance(body,dict) or set(body)!={"revision","command"}:raise ValueError("Invalid command envelope")
                    result=host.mutate(body["revision"],body["command"])
                self.reply(200,result)
            except ConflictError:self.reply(409,{"error":"Stale revision; query again"})
            except (ValueError,TypeError,RecursionError,UnicodeError):self.reply(400,{"error":"Invalid request"})
            except (OSError,sqlite3.Error):self.reply(503,{"error":"Storage unavailable"})
    return HTTPServer(("127.0.0.1",port),Handler)

def launch(path,port=8766,seconds_per_day=0,backup_dir=None,backup_every=300,checkpoint_interval=32):
    integer(seconds_per_day,0,86400,"seconds per day");integer(backup_every,10,86400,"backup interval")
    token=os.environ.get("EVERCORE_HOST_TOKEN","")
    host=Host(JournalStore(path,checkpoint_interval));stop=threading.Event()
    with make_server(host,token,port,read_token=os.environ.get("EVERCORE_HOST_READ_TOKEN") or None) as server:
        def work():
            tick=time.monotonic()+seconds_per_day;backup=time.monotonic()+backup_every;created=[]
            while not stop.wait(.25):
                try:
                    now=time.monotonic()
                    if seconds_per_day and now>=tick:
                        with host.lock:
                            if not host.world.systems or not host.world.systems.stopped(host.world):host.mutate(host.revision,{"op":"advance","days":1})
                        tick=now+seconds_per_day
                    if backup_dir and now>=backup:
                        from pathlib import Path
                        dest=Path(backup_dir);dest.mkdir(parents=True,exist_ok=True)
                        with host.lock:
                            path=dest/f"world-{host.revision}-{time.time_ns()}.db";host.store.backup(path);created.append(path)
                            if len(created)>10:created.pop(0).unlink()
                        backup=now+backup_every
                except (ValueError,ConflictError,OSError,sqlite3.Error):
                    with host.lock:host.last_error="Background operation stopped; inspect storage and restart."
                    return
        t=threading.Thread(target=work,daemon=True);t.start()
        print(f"EVERCORE host http://127.0.0.1:{server.server_port} (Ctrl+C to stop)",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:stop.set();t.join()
