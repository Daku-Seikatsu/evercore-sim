"""SQLite snapshot with atomic compare-and-swap revisions and bounded catch-up."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from .engine import World, canonical, MAX_ADVANCE
from .scenario import integer

MAX_SNAPSHOT = 64 * 1024 * 1024

class ConflictError(RuntimeError):
    """Another writer saved a newer version."""

class WorldStore:
    def __init__(self, path):
        self.path = Path(path)
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA trusted_schema=OFF")
        return db
    def create(self, world, now=None):
        # Exclusive file creation prevents accidental overwrite.
        with self.path.open("xb"):
            pass
        try:
            with closing(self._connect()) as db, db:
                db.execute("CREATE TABLE world (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, saved_at INTEGER NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL)")
                payload, digest = self._encode(world)
                db.execute("INSERT INTO world VALUES (1,1,?,?,?)", (self._now(now),payload,digest))
        except Exception:
            self.path.unlink(missing_ok=True)
            raise
        return 1
    @staticmethod
    def _now(now):
        return integer(int(time.time()) if now is None else now,0,2**63-1,"timestamp")
    @staticmethod
    def _encode(world):
        payload = canonical(world.snapshot())
        encoded=payload.encode()
        if len(encoded) > MAX_SNAPSHOT:
            raise ValueError("snapshot exceeds size limit")
        return payload, hashlib.sha256(encoded).hexdigest()
    def load(self):
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        with closing(self._connect()) as db:
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_SNAPSHOT+1024)
            row = db.execute("SELECT revision,saved_at,payload,digest FROM world WHERE id=1").fetchone()
        if not row:
            raise ValueError("world snapshot missing")
        revision, saved_at, payload, digest = row
        integer(revision,1,2**63-2,"revision")
        self._now(saved_at)
        if not isinstance(payload,str) or len(payload.encode()) > MAX_SNAPSHOT or hashlib.sha256(payload.encode()).hexdigest() != digest:
            raise ValueError("snapshot checksum mismatch")
        return World.restore(json.loads(payload)), revision, saved_at
    def save(self, world, revision, now=None):
        integer(revision,1,2**63-2,"revision")
        payload, digest = self._encode(world)
        with closing(self._connect()) as db, db:
            result = db.execute("UPDATE world SET revision=revision+1,saved_at=?,payload=?,digest=? WHERE id=1 AND revision=?",
                (self._now(now), payload,digest,revision))
            if result.rowcount != 1:
                raise ConflictError("stale revision; reload before saving")
        return revision+1
    def backup(self, destination):
        """Consistent SQLite backup; never overwrite and retain original schema/revision."""
        target=WorldStore(destination)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        # Reject invalid source before copying; validate again after the snapshot.
        self.load()
        with target.path.open("xb"):
            pass
        try:
            with closing(self._connect()) as source, closing(target._connect()) as output:
                source.backup(output)
            world,revision,anchor=target.load()
            return {"revision":revision,"saved_at":anchor,"day":world.day,"digest":world.digest()}
        except Exception:
            target.path.unlink(missing_ok=True)
            raise

    def migrate(self, destination):
        """Copy a legacy/current checkpoint to the current schema, preserving elapsed anchor."""
        world,_,anchor=self.load()
        target=WorldStore(destination)
        target.create(world,now=anchor)
        try:
            restored,revision,saved_at=target.load()
            if restored.digest()!=world.digest() or anchor!=saved_at:
                raise ValueError("migration verification failed")
        except Exception:
            target.path.unlink(missing_ok=True)
            raise
        return {"revision":revision,"saved_at":saved_at,"day":restored.day,
                "schema":restored.snapshot()["schema"],"digest":restored.digest()}

    def catch_up(self, seconds_per_day=60, max_days=365, now=None):
        integer(seconds_per_day,1,86400,"seconds_per_day")
        integer(max_days,1,MAX_ADVANCE,"max_days")
        world, rev, anchor = self.load()
        current = self._now(now)
        elapsed_days = max(0,current-anchor)//seconds_per_day
        days = min(elapsed_days,max_days)
        if days:
            world.advance(days)
            # Keep unprocessed elapsed time; repeated calls can drain the backlog.
            self.save(world,rev,anchor+days*seconds_per_day)
        return world, days, elapsed_days-days
