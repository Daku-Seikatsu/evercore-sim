"""Incremental command journal over periodic validated checkpoints.

Only deterministic allowlisted commands are replayed; no Python object serialization.
"""
from contextlib import closing
from pathlib import Path
import hashlib,json,sqlite3
from .engine import World,canonical
from .storage import WorldStore,ConflictError,MAX_SNAPSHOT
from .scenario import integer
from .protocol import dispatch

MUTATIONS=frozenset(("advance","adventure_action","transfer_food","transfer_resource","political_action"))
MAX_TAIL=128
MAX_COMMAND=8192

def command(world,request):
    if not isinstance(request,dict) or not isinstance(request.get("op"),str) or request["op"] not in MUTATIONS:
        raise ValueError("Unsupported journal command")
    if len(canonical(request).encode())>MAX_COMMAND:raise ValueError("Command too large")
    if request["op"]=="advance":
        if world.systems and world.systems.stopped(world):raise ValueError("Scenario ended")
        days=integer(request.get("days",1),1,20,"days")
        if days*world.scenario.max_population>200000:raise ValueError("Tick budget exceeded")
    return dispatch(world,request)

class JournalStore:
    def __init__(self,path,interval=32):
        self.path=Path(path);self.interval=integer(interval,1,MAX_TAIL,"checkpoint interval")
    def _connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.execute("PRAGMA trusted_schema=OFF")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,MAX_SNAPSHOT+1024)
        return db
    def create(self,world):
        payload,digest=WorldStore._encode(world)
        with self.path.open("xb"):pass
        try:
            with closing(self._connect()) as db,db:
                db.execute("CREATE TABLE checkpoint(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL)")
                db.execute("CREATE TABLE journal(revision INTEGER PRIMARY KEY, command TEXT NOT NULL, digest TEXT NOT NULL)")
                db.execute("INSERT INTO checkpoint VALUES(1,1,?,?)",(payload,digest))
        except Exception:self.path.unlink(missing_ok=True);raise
        return 1
    def load(self):
        if not self.path.is_file():raise FileNotFoundError(self.path)
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            row=db.execute("SELECT revision,payload,digest FROM checkpoint WHERE id=1").fetchone()
            if not row:raise ValueError("Missing checkpoint")
            rev,payload,digest=row
            tail=db.execute("SELECT revision,CASE WHEN length(command)<=8192 THEN command ELSE NULL END,CASE WHEN length(digest)=64 THEN digest ELSE NULL END FROM journal ORDER BY revision LIMIT ?",(MAX_TAIL+1,)).fetchall()
        integer(rev,1,2**63-2,"revision")
        if not isinstance(payload,str) or len(payload.encode())>MAX_SNAPSHOT or hashlib.sha256(payload.encode()).hexdigest()!=digest or len(tail)>MAX_TAIL:raise ValueError("Corrupt journal checkpoint")
        w=World.restore(json.loads(payload))
        for nextrev,raw,expected in tail:
            if nextrev!=rev+1 or not isinstance(raw,str) or len(raw.encode())>MAX_COMMAND:raise ValueError("Corrupt journal sequence")
            command(w,json.loads(raw))
            if w.digest()!=expected:raise ValueError("Corrupt journal replay")
            rev=nextrev
        return w,rev
    def append(self,world,revision,request):
        """Caller owns world exclusively; discard/reload on any exception."""
        integer(revision,1,2**63-2,"revision")
        raw=canonical(request)
        if len(raw.encode())>MAX_COMMAND:raise ValueError("Command too large")
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            cp=db.execute("SELECT revision FROM checkpoint WHERE id=1").fetchone()[0]
            latest=db.execute("SELECT MAX(revision) FROM journal").fetchone()[0] or cp
            if revision!=latest:raise ConflictError("Stale journal revision")
            result=command(world,request)
            nextrev=revision+1
            payload,digest=WorldStore._encode(world)
            if nextrev-cp>=self.interval:
                db.execute("UPDATE checkpoint SET revision=?,payload=?,digest=? WHERE id=1",(nextrev,payload,digest))
                db.execute("DELETE FROM journal")
            else:db.execute("INSERT INTO journal VALUES(?,?,?)",(nextrev,raw,digest))
        return result,nextrev
    def backup(self,destination):
        target=JournalStore(destination,self.interval)
        self.load()
        with target.path.open("xb"):pass
        try:
            with closing(self._connect()) as src,closing(target._connect()) as dst:src.backup(dst)
            w,rev=target.load()
            return {"day":w.day,"revision":rev,"digest":w.digest()}
        except Exception:target.path.unlink(missing_ok=True);raise
