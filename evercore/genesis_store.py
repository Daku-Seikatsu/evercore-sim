"""Separate SQLite Genesis snapshot, immutable packs and atomic revision CAS."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from .genesis import GenesisWorld,canonical,number
from .prompt_world import _strict_json
from .storage import ConflictError

MAX_SAVE=32*1024*1024
class GenesisStore:
    def __init__(self,path):self.path=Path(path)
    def _connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.execute("PRAGMA trusted_schema=OFF")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,MAX_SAVE+1024)
        return db
    def _encode(self,w):
        payload=canonical(w.snapshot())
        if len(payload.encode())>MAX_SAVE:raise ValueError("Genesis snapshot too large")
        return payload,hashlib.sha256(payload.encode()).hexdigest()
    @staticmethod
    def _identity(w):return hashlib.sha256(canonical({"spec":w.spec,"seed":w.seed}).encode()).hexdigest()
    def create(self,w):
        payload,digest=self._encode(w)
        with self.path.open("xb"):pass
        try:
            with closing(self._connect()) as db,db:
                db.execute("CREATE TABLE genesis (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL,payload TEXT NOT NULL,digest TEXT NOT NULL,identity TEXT NOT NULL)")
                db.execute("INSERT INTO genesis VALUES(1,1,?,?,?)",(payload,digest,self._identity(w)))
        except Exception:
            self.path.unlink(missing_ok=True);raise
        return 1
    def load(self):
        if not self.path.is_file():raise FileNotFoundError(self.path)
        with closing(self._connect()) as db:
            row=db.execute("SELECT revision,payload,digest,identity FROM genesis WHERE id=1").fetchone()
        if not row:raise ValueError("Missing Genesis snapshot")
        rev,payload,digest,identity=row
        number(rev,1,2**63-2,"revision")
        if not isinstance(payload,str) or len(payload.encode())>MAX_SAVE or hashlib.sha256(payload.encode()).hexdigest()!=digest:
            raise ValueError("Genesis checksum mismatch")
        w=GenesisWorld.restore(_strict_json(payload,MAX_SAVE))
        if self._identity(w)!=identity:raise ValueError("Genesis identity mismatch")
        return w,rev
    def save(self,w,rev):
        number(rev,1,2**63-3,"revision")
        payload,digest=self._encode(w)
        with closing(self._connect()) as db,db:
            result=db.execute("UPDATE genesis SET revision=revision+1,payload=?,digest=? WHERE id=1 AND revision=? AND identity=?",(payload,digest,rev,self._identity(w)))
            if result.rowcount!=1:raise ConflictError("Stale Genesis revision or mismatched world identity")
        return rev+1
    def backup(self,target):
        w,rev=self.load()
        destination=GenesisStore(target)
        destination.create(w)
        restored,_=destination.load()
        if restored.digest()!=w.digest():raise ValueError("Backup validation failed")
        return {"digest":w.digest(),"source_revision":rev,"backup_revision":1}
