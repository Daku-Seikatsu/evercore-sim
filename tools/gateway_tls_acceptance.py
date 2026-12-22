"""Live loopback HTTPS gateway acceptance with ephemeral test certificates."""
import http.client
import json
from pathlib import Path
import secrets
import ssl
import subprocess
import tempfile
import threading
from dataclasses import replace

from evercore import World,Scenario
from evercore.gateway import Gateway,Binding,hash_token
from evercore.gateway_https import make_https_server
from evercore.host import Host
from evercore.journal import JournalStore

def main():
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory);key=path/"test.key";cert=path/"test.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True,timeout=30)
        hosts={}
        for name in ("one","two"):
            store=JournalStore(path/(name+".db"))
            store.create(World(replace(Scenario.demo(),spatial_enabled=True,adventure_enabled=True)))
            hosts[name]=Host(store)
        player=secrets.token_hex(32);observer=secrets.token_hex(32)
        gateway=Gateway(hosts,[Binding(hash_token(player),"one","player"),Binding(hash_token(observer),"two")],requests_per_minute=4)
        context=ssl.create_default_context(cafile=str(cert))
        with make_https_server(gateway,cert,key) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                untrusted=http.client.HTTPSConnection("127.0.0.1",server.server_port,context=ssl.create_default_context(),timeout=5)
                try:
                    try:untrusted.connect()
                    except ssl.SSLCertVerificationError:pass
                    else:raise AssertionError("Untrusted test cert was accepted")
                finally:untrusted.close()
                def post(token,world,action,body,extra=None):
                    c=http.client.HTTPSConnection("127.0.0.1",server.server_port,context=context,timeout=5)
                    try:
                        c.request("POST",f"/v1/world/{world}/{action}",body=json.dumps(body),headers={"Content-Type":"application/json","Authorization":"Bearer "+token,**(extra or {})})
                        with c.getresponse() as r:return r.status,json.loads(r.read())
                    finally:c.close()
                assert post(player,"one","query",{"op":"status"})[0]==200
                assert post(player,"two","query",{"op":"status"})[0]==403
                assert post(observer,"two","command",{"revision":1,"command":{"op":"adventure_action","command":{"action":"join","actor":1}}})[0]==403
                assert post(player,"one","command",{"revision":1,"command":{"op":"advance","days":1}})[0]==403
                assert post(player,"one","query",{"op":"status"},{"Origin":"https://example.invalid"})[0]==403
                body={"revision":1,"command":{"op":"adventure_action","command":{"action":"join","actor":1}}}
                assert post(player,"one","command",body)[0]==200
                assert post(player,"one","command",body)[0]==409
                assert post(player,"one","query",{"op":"status"})[0]==200
                assert post(player,"one","query",{"op":"status"})[0]==429
                assert post(observer,"two","query",{"op":"status"})[0]==200
                assert hosts["one"].revision==2 and hosts["two"].revision==1
                restored,revision=hosts["one"].store.load()
                assert restored.digest()==hosts["one"].world.digest() and revision==2
                print("HTTPS gateway PASS: verified certificate, scoped mutation, denied cross-world/observer/admin access, stale revision, origin, rate limit and recovery")
            finally:server.shutdown();thread.join()
if __name__=="__main__":main()
