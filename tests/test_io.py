import io
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from evercore import World, WorldStore, Scenario, TownSpec
from evercore.storage import ConflictError
from evercore.protocol import serve
from evercore.report import write_report

class IOTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.store=WorldStore(self.root/"world.db")
    def tearDown(self): self.tmp.cleanup()
    def test_create_load_version(self):
        w=World(); revision=self.store.create(w,now=100)
        r,rev,anchor=self.store.load()
        self.assertEqual((rev,anchor),(revision,100)); self.assertEqual(r.digest(),w.digest())
    def test_create_no_overwrite(self):
        self.store.create(World())
        with self.assertRaises(FileExistsError): self.store.create(World(seed=99))
    def test_stale_writer(self):
        self.store.create(World(),now=100)
        a,rev,_=self.store.load(); b,_,_=self.store.load()
        a.advance(10); self.store.save(a,rev,now=110)
        with self.assertRaises(ConflictError): self.store.save(b,rev)
        self.assertEqual(self.store.load()[0].day,10)
    def test_catchup_remainder(self):
        self.store.create(World(),now=100)
        w,done,pending=self.store.catch_up(10,3,now=157)
        self.assertEqual((w.day,done,pending),(3,3,2))
        w,done,pending=self.store.catch_up(10,3,now=157)
        self.assertEqual((w.day,done,pending),(5,2,0))
        self.assertEqual(self.store.load()[2],150)
    def test_clock_rollback(self):
        self.store.create(World(),now=100)
        w,done,pending=self.store.catch_up(now=99)
        self.assertEqual((w.day,done,pending),(0,0,0))
        self.assertEqual(self.store.load()[2],100)
    def test_corruption(self):
        self.store.create(World())
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("UPDATE world SET payload='{}'")
        with self.assertRaisesRegex(ValueError,"checksum"): self.store.load()
    def test_protocol(self):
        w=World(); out=io.StringIO()
        serve(w,io.BytesIO(b'{"op":"advance","days":4}\n{"op":"events","limit":1}\n{"op":"advance","days":999999}\n'),out)
        first,second,third=map(json.loads,out.getvalue().splitlines())
        self.assertTrue(first["ok"]); self.assertEqual(first["result"]["day"],4)
        self.assertEqual(len(second["result"]["events"]),1); self.assertFalse(third["ok"])
        self.assertEqual(w.day,4)
    def test_protocol_oversized(self):
        out=io.StringIO(); w=World()
        serve(w,io.BytesIO(b"x"*9000+b'\n{"op":"advance"}\n'),out)
        self.assertFalse(json.loads(out.getvalue())["ok"]); self.assertEqual(w.day,0)
    def test_report_escapes_markup(self):
        w=World(Scenario("</script><script>alert(1)</script>",(TownSpec("A",7),TownSpec("B",7))))
        p=self.root/"report.html"; write_report(w,p); txt=p.read_text()
        self.assertNotIn("</script><script>alert(1)</script>",txt)
        self.assertIn("\\u003c/script",txt)
        with self.assertRaises(FileExistsError): write_report(w,p)
    def test_invalid_scenario_json(self):
        p=self.root/"bad.json"; p.write_text('{"name":"x","towns":[]}')
        with self.assertRaises(ValueError): Scenario.load(p)
    def test_large_scenario(self):
        p=self.root/"large.json"; p.write_bytes(b" "*128001)
        with self.assertRaises(ValueError): Scenario.load(p)
