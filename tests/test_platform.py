from dataclasses import replace,asdict
from contextlib import closing
from pathlib import Path
import http.client,json,sqlite3,tempfile,threading,unittest
from evercore import World,Scenario,Systems,Resource,Job,Faction,Objective,plan_world
from evercore.journal import JournalStore
from evercore.host import Host,make_server
from evercore.client import HostClient
from evercore.storage import ConflictError
from test_prompt_world import draft,local_server,envelope

def custom():
    spec=Systems((Resource("ore","Ore",50,1000),Resource("parts","Parts",20,1000)),
                 (Job("mine","Miner","farmer","ore",2),Job("make","Maker","artisan","parts",1,"ore",2)),
                 (Faction("union","Union",1,(1,2,3),"parts",5,7),),(Objective("milestone","Make parts","parts",70),))
    return World(replace(Scenario.demo(),systems=spec))

class PlatformTests(unittest.TestCase):
    def test_production_objectives_and_restore(self):
        w=custom();w.advance(30)
        self.assertGreater(w.systems.stock[1]["parts"],20)
        self.assertIn("milestone",w.systems.completed)
        self.assertTrue(any(e.kind=="system_levy" for e in w.events))
        self.assertEqual(w.snapshot()["schema"],8)
        b=World.restore(w.snapshot());w.advance(30);b.advance(30);self.assertEqual(w.digest(),b.digest())

    def test_resource_transfer_conservation_and_rejection(self):
        w=custom();before=sum(s["ore"] for s in w.systems.stock.values())
        w.transfer_resource(1,2,"ore",10)
        self.assertEqual(sum(s["ore"] for s in w.systems.stock.values()),before)
        for args in ((1,2,"ore",999),(1,1,"ore",1),(1,2,"unknown",1),(True,2,"ore",1)):
            d=w.digest()
            with self.assertRaises(ValueError):w.transfer_resource(*args)
            self.assertEqual(d,w.digest())

    def test_recipe_caps_and_no_negative_stock(self):
        s=Systems((Resource("a","A",0,9),Resource("b","B",0,3)),(Job("make","Maker","artisan","b",1,"a",2),))
        w=World(replace(Scenario.demo(),systems=s));w.advance(20)
        self.assertTrue(all(v["b"]==0 and v["a"]==0 for v in w.systems.stock.values()))
        with self.assertRaises(ValueError):Systems(s.resources,(Job("bad","Bad","farmer","unknown"),))
        with self.assertRaises(ValueError):Resource("bad","Bad",100,1)
        raw=w.snapshot();raw["systems"]["stock"]["1"]["b"]=4
        with self.assertRaises(ValueError):World.restore(raw)

    def test_prompt_systems_and_model(self):
        p=plan_world("A space colony with 3 towns",backend="offline",systems=True)
        self.assertEqual(p.scenario.systems.resources[0].key,"ore")
        raw=draft();raw["systems"]=asdict(custom().scenario.systems)
        # Fixture has two settlements; invalid faction town should be rejected.
        raw["systems"]["factions"]=()
        with local_server([(200,{},envelope(raw))]) as (port,_):
            p=plan_world("Two towns with 55 people",backend="ollama",port=port,systems=True)
        self.assertEqual(p.scenario.systems.resources[1].key,"parts")

    def test_journal_replay_compaction_and_backup(self):
        with tempfile.TemporaryDirectory() as d:
            s=JournalStore(Path(d)/"journal.db",3);w=custom();rev=s.create(w)
            for _ in range(5):_,rev=s.append(w,rev,{"op":"advance","days":1})
            a,r=s.load();self.assertEqual((a.digest(),r),(w.digest(),rev))
            with closing(sqlite3.connect(s.path)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM journal").fetchone()[0],2)
            b=Path(d)/"backup.db";s.backup(b);self.assertEqual(JournalStore(b).load()[0].digest(),w.digest())
            with self.assertRaises(FileExistsError):s.backup(b)
            with self.assertRaises(ConflictError):s.append(w,rev-1,{"op":"advance"})

    def test_journal_corruption_and_invalid_commands(self):
        with tempfile.TemporaryDirectory() as d:
            s=JournalStore(Path(d)/"j.db");w=custom();r=s.create(w)
            with self.assertRaises(ValueError):s.append(w,r,{"op":"advance","days":21})
            self.assertEqual(s.load()[1],r)
            _,r=s.append(w,r,{"op":"advance","days":1})
            with closing(sqlite3.connect(s.path)) as db,db:db.execute("UPDATE journal SET digest='bad'")
            with self.assertRaises(ValueError):s.load()

    def test_authenticated_http_and_sdk(self):
        with tempfile.TemporaryDirectory() as d:
            s=JournalStore(Path(d)/"j.db");s.create(custom());host=Host(s);token="a"*32
            with make_server(host,token,0) as server:
                t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
                try:
                    c=HostClient(token,server.server_port);state=c.query("systems")
                    self.assertTrue(state["result"]["enabled"])
                    rev=c.command(state["revision"],"advance",days=1)["revision"]
                    with self.assertRaises(ValueError):c.command(state["revision"],"advance",days=1)
                    with self.assertRaises(ValueError):c.query("advance",days=1)
                    with self.assertRaises(ValueError):HostClient("b"*32,server.server_port).health()
                    with self.assertRaises(ValueError):c.command(rev,"transfer_resource",source=1,target=2,resource="ore",amount=999999)
                    self.assertEqual(c.health()["revision"],rev)
                    conn=http.client.HTTPConnection("127.0.0.1",server.server_port)
                    conn.request("POST","/v1/query",body='{"op":"status"}',headers={"Authorization":"Bearer "+token,"Content-Type":"application/json","Origin":"https://evil.example"})
                    self.assertEqual(conn.getresponse().status,403);conn.close()
                finally:server.shutdown();t.join()
            self.assertEqual(s.load()[0].digest(),host.world.digest())

    def test_host_restart_replay(self):
        with tempfile.TemporaryDirectory() as d:
            s=JournalStore(Path(d)/"j.db");s.create(custom());h=Host(s)
            h.mutate(h.revision,{"op":"advance","days":10});h.mutate(h.revision,{"op":"transfer_resource","source":1,"target":2,"resource":"ore","amount":1})
            restarted=Host(s);self.assertEqual(restarted.world.digest(),h.world.digest());self.assertEqual(h.revision,restarted.revision)

    def test_studio_authored_scenario(self):
        from evercore.studio import Studio
        with tempfile.TemporaryDirectory() as d:
            studio=Studio(Path(d)/"world.db")
            raw=studio.dispatch({"op":"scenario_example"})
            self.assertTrue(studio.dispatch({"op":"validate_scenario","scenario":raw})["valid"])
            self.assertFalse(studio.store.path.exists())
            state=studio.dispatch({"op":"create_scenario","scenario":raw,"seed":5})
            self.assertTrue(state["systems"]["enabled"]);self.assertEqual(state["world"]["seed"],5)
            with self.assertRaises(ValueError):studio.dispatch({"op":"create_scenario","scenario":raw})
            self.assertEqual(studio.dispatch({"op":"scenario"}),raw)

    def test_interrupted_transaction_recovers(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as d:
            s=JournalStore(Path(d)/"j.db");w=custom();r=s.create(w)
            _,r=s.append(w,r,{"op":"advance","days":1})
            script="import os,sqlite3,sys; db=sqlite3.connect(sys.argv[1]); db.execute('BEGIN IMMEDIATE'); db.execute('DELETE FROM journal'); os._exit(17)"
            result=subprocess.run([sys.executable,"-c",script,str(s.path)],timeout=10)
            self.assertEqual(result.returncode,17)
            restored,rev=s.load()
            self.assertEqual((restored.digest(),rev),(w.digest(),r))
