"""Transport-independent single-owner world authorization boundary.

This adapter is for a trusted application server. It deliberately does not
listen on a public interface, issue identities, or terminate TLS.
"""
from collections import deque
from dataclasses import dataclass
import hashlib
import secrets
import threading
import time

from .host import Host, READS
from .journal import MAX_COMMAND
from .engine import canonical
from .rules import integer


class AccessDenied(ValueError):
    """Generic denial; no world lookup result is disclosed."""


class RateExceeded(ValueError):
    """The authenticated principal exceeded its request budget."""


@dataclass(frozen=True)
class Binding:
    token_digest: str
    world: str
    role: str = "observer"


def hash_token(token):
    if not isinstance(token,str) or not token.isascii() or not token.isalnum() or not 32<=len(token)<=256:
        raise AccessDenied("Access denied")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


class Gateway:
    """One player credential per isolated world; observers are read-only.

    Trusted operators own advance, transfers, politics, storage and world setup.
    Client requests cannot select world paths or administrative operations.
    """
    def __init__(self,worlds,bindings,requests_per_minute=120):
        if not isinstance(worlds,dict) or not 1<=len(worlds)<=128 or any(not isinstance(k,str) or not k or len(k)>64 or not isinstance(v,Host) for k,v in worlds.items()):
            raise ValueError("Invalid gateway worlds")
        paths=[v.store.path.resolve() for v in worlds.values()]
        # Distinct filenames alone do not isolate hard-linked database files.
        identities=set()
        for path in paths:
            stat=path.stat()
            if stat.st_ino:
                identity=(stat.st_dev,stat.st_ino)
                if identity in identities:raise ValueError("Gateway worlds must use distinct storage")
                identities.add(identity)
        if len(set(paths))!=len(worlds):
            raise ValueError("Gateway worlds must use distinct storage")
        if not isinstance(bindings,(tuple,list)) or not 1<=len(bindings)<=1024:
            raise ValueError("Invalid gateway bindings")
        seen=set();players=set()
        for b in bindings:
            if not isinstance(b,Binding) or not isinstance(b.token_digest,str) or len(b.token_digest)!=64 or any(c not in "0123456789abcdef" for c in b.token_digest) or b.token_digest in seen or not isinstance(b.world,str) or b.world not in worlds or b.role not in ("observer","player"):
                raise ValueError("Invalid gateway binding")
            seen.add(b.token_digest)
            if b.role=="player":
                if b.world in players:raise ValueError("Only one player per isolated world")
                players.add(b.world)
        self._worlds=dict(worlds)
        self._bindings=tuple(bindings)
        self._limit=integer(requests_per_minute,1,3600,"request rate")
        self._buckets={b.token_digest:deque() for b in bindings}
        self._lock=threading.Lock()

    def request(self,token,world,request,revision=None):
        digest=hash_token(token)
        binding=None
        for b in self._bindings:
            if secrets.compare_digest(b.token_digest,digest):binding=b
        if binding is None or not isinstance(world,str) or binding.world!=world:
            raise AccessDenied("Access denied")
        if not isinstance(request,dict) or not isinstance(request.get("op"),str):
            raise ValueError("Invalid request")
        try:size=len(canonical(request).encode())
        except (TypeError,ValueError,RecursionError,UnicodeError) as exc:raise ValueError("Invalid request") from exc
        if size>MAX_COMMAND:raise ValueError("Request too large")
        op=request["op"]
        if op not in READS and not (op=="adventure_action" and binding.role=="player"):
            raise AccessDenied("Access denied")
        with self._lock:
            q=self._buckets[digest];now=time.monotonic()
            while q and now-q[0]>=60:q.popleft()
            if len(q)>=self._limit:raise RateExceeded("Request rate exceeded")
            q.append(now)
        host=self._worlds[world]
        if op in READS:
            if revision is not None:raise ValueError("Unexpected revision")
            return host.query(request)
        return host.mutate(revision,request)
