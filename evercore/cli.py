"""Command line operations; paths are local and deliberately explicit."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys
import time
from . import World, WorldStore, Scenario, __version__
from .storage import ConflictError
from .protocol import serve
from .report import write_report

def main(argv=None):
    p=argparse.ArgumentParser(prog="evercore",description="Autonomous worlds. Traceable stories.")
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="command",required=True)
    init=sub.add_parser("init"); init.add_argument("db"); init.add_argument("--seed",type=int,default=42); init.add_argument("--scenario")
    watch=sub.add_parser("watch"); watch.add_argument("db"); watch.add_argument("--interval",type=int,default=60); watch.add_argument("--ticks",type=int,default=0)
    run=sub.add_parser("run"); run.add_argument("db"); run.add_argument("--days",type=int,default=30)
    catch=sub.add_parser("catch-up"); catch.add_argument("db"); catch.add_argument("--seconds-per-day",type=int,default=60); catch.add_argument("--max-days",type=int,default=365)
    for name in ("status","chronicle","report","ipc","events","explain"):
        x=sub.add_parser(name); x.add_argument("db")
        if name=="chronicle": x.add_argument("--limit",type=int,default=10)
        if name=="report": x.add_argument("output")
        if name=="events": x.add_argument("--limit",type=int,default=50)
        if name=="explain": x.add_argument("event",type=int)
    a=p.parse_args(argv); store=WorldStore(a.db)
    try:
        if a.command=="init":
            w=World(Scenario.load(a.scenario) if a.scenario else None,a.seed)
            store.create(w); result=w.summary()
        elif a.command=="catch-up":
            w,days,pending=store.catch_up(a.seconds_per_day,a.max_days)
            result={"advanced":days,"pending":pending,"world":w.summary()}
        else:
            w,revision,_=store.load()
            if a.command=="watch":
                from .scenario import integer
                integer(a.interval,1,86400,"interval"); integer(a.ticks,0,36500,"ticks")
                completed=0
                try:
                    while not a.ticks or completed<a.ticks:
                        time.sleep(a.interval)
                        w.advance(1)
                        revision=store.save(w,revision)
                        completed+=1
                        print(json.dumps(w.summary(),ensure_ascii=True),flush=True)
                except KeyboardInterrupt:
                    pass
                return 0
            elif a.command=="run":
                w.advance(a.days); store.save(w,revision); result=w.summary()
            elif a.command=="status": result=w.summary()
            elif a.command=="chronicle": result=w.chronicle(a.limit)
            elif a.command=="explain": result=w.explain(a.event)
            elif a.command=="events":
                from .scenario import integer
                integer(a.limit,1,1000,"limit"); result=[asdict(e) for e in w.events[-a.limit:]]
            elif a.command=="ipc":
                serve(w,sys.stdin.buffer,sys.stdout)
                # IPC is intentionally ephemeral: no unattended writes.
                return 0
            else:
                write_report(w,Path(a.output)); result={"report":a.output,"day":w.day}
        print(json.dumps(result,indent=2,ensure_ascii=True))
        return 0
    except (ValueError,TypeError,RecursionError,OSError,sqlite3.Error,ConflictError) as exc:
        print(f"evercore: {exc}",file=sys.stderr)
        return 1
