"""Live headless native Godot 4 integration acceptance against a disposable host."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import threading

from evercore import World,Scenario
from evercore.host import Host,make_server
from evercore.journal import JournalStore

def main():
    binary=shutil.which("godot4") or shutil.which("godot")
    if not binary:raise RuntimeError("Godot 4 required")
    with tempfile.TemporaryDirectory() as d:
        project=Path(d)/"godot"
        shutil.copytree(Path(__file__).resolve().parents[1]/"examples/godot",project,ignore=shutil.ignore_patterns(".godot"))
        store=JournalStore(Path(d)/"world.db");store.create(World(Scenario.demo()))
        host=Host(store);token=secrets.token_hex(32);reader=secrets.token_hex(32)
        with make_server(host,token,0,read_token=reader) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                env={**os.environ,"EVERCORE_HOST_TOKEN":token,"EVERCORE_HOST_READ_TOKEN":reader}
                subprocess.run([binary,"--headless","--path",str(project),"--script","host_smoke.gd","--",str(server.server_port)],env=env,check=True,timeout=60)
                restored,rev=store.load()
                assert restored.day==1 and rev==2 and restored.digest()==host.world.digest()
                print("Godot host persistence and replay verified")
            finally:server.shutdown();thread.join()
if __name__=="__main__":main()
