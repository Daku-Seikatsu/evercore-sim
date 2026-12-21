"""Loopback HTTPS reference transport for the isolated-world gateway.

No public bind or account provisioning. Certificates and token bindings are
operator-supplied; this is not a production multiplayer deployment.
"""
import json
import re
import ssl
from http.server import HTTPServer, BaseHTTPRequestHandler

from .gateway import Gateway, AccessDenied, RateExceeded
from .journal import MAX_COMMAND
from .host import READS
import sqlite3
from .rules import integer
from .storage import ConflictError

MAX_RESPONSE=16*1024*1024
ROUTE=re.compile(r"/v1/world/([A-Za-z0-9_-]{1,64})/(query|command)\Z")


def make_https_server(gateway,certfile,keyfile,port=0):
    if not isinstance(gateway,Gateway):raise ValueError("Invalid gateway")
    integer(port,0,65535,"port")
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile,keyfile)

    class Server(HTTPServer):
        def get_request(self):
            sock,address=super().get_request()
            try:
                sock.settimeout(5)
                return context.wrap_socket(sock,server_side=True),address
            except (OSError,ssl.SSLError):
                sock.close()
                raise

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            super().setup();self.connection.settimeout(5)
        def reply(self,status,value):
            payload=json.dumps(value,ensure_ascii=True,allow_nan=False).encode()
            if len(payload)>MAX_RESPONSE:status,payload=413,b'{"error":"Response too large"}'
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Connection","close")
            self.end_headers()
            self.close_connection=True
            self.wfile.write(payload)
        def do_GET(self):self.reply(405,{"error":"POST required"})
        def do_POST(self):
            # No cross-origin/browser credentials or alternate Host aliases.
            if self.headers.get_all("Host")!=[f"127.0.0.1:{self.server.server_port}"] or self.headers.get("Origin") is not None:
                return self.reply(403,{"error":"Access denied"})
            auth=self.headers.get_all("Authorization") or []
            if len(auth)!=1 or not auth[0].startswith("Bearer "):
                return self.reply(403,{"error":"Access denied"})
            route=ROUTE.fullmatch(self.path)
            if route is None:return self.reply(404,{"error":"Not found"})
            if self.headers.get("Transfer-Encoding") is not None or self.headers.get_all("Content-Type")!=["application/json"]:
                return self.reply(415,{"error":"Expected JSON"})
            try:
                lengths=self.headers.get_all("Content-Length") or []
                if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdecimal():raise ValueError("Invalid length")
                size=int(lengths[0])
                if not 1<=size<=MAX_COMMAND:return self.reply(413,{"error":"Request too large"})
                raw=self.rfile.read(size)
                if len(raw)!=size:raise ValueError("Truncated body")
                def unique(pairs):
                    data={}
                    for k,v in pairs:
                        if k in data:raise ValueError("Duplicate key")
                        data[k]=v
                    return data
                def nonfinite(_):raise ValueError("Invalid number")
                request=json.loads(raw,object_pairs_hook=unique,parse_constant=nonfinite)
                if not isinstance(request,dict):raise ValueError("Invalid request")
                world,action=route.groups()
                if action=="query":
                    if not isinstance(request.get("op"),str) or request["op"] not in READS:raise AccessDenied("Access denied")
                    result=gateway.request(auth[0][7:],world,request)
                else:
                    if set(request)!={"revision","command"} or not isinstance(request["command"],dict) or request["command"].get("op")!="adventure_action":raise AccessDenied("Access denied")
                    result=gateway.request(auth[0][7:],world,request["command"],request["revision"])
                self.reply(200,result)
            except AccessDenied:self.reply(403,{"error":"Access denied"})
            except RateExceeded:self.reply(429,{"error":"Request limit exceeded"})
            except ConflictError:self.reply(409,{"error":"Stale revision"})
            except (ValueError,TypeError,RecursionError,UnicodeError):self.reply(400,{"error":"Invalid request"})
            except (OSError,sqlite3.Error):self.reply(503,{"error":"Service unavailable"})
    return Server(("127.0.0.1",port),Handler)
