"""Explicit Genesis commands; v1 World and databases remain unchanged."""
import argparse
import json
from pathlib import Path
import sys
import time
import sqlite3
from .genesis import GenesisWorld,validate,number,living_clock,living_agents,autonomous_minds,navigable_world
from .genesis_store import GenesisStore
from .genesis_lab import lab
from .genesis_architect import architect, extract_contract, validate_contract, verify_contract
from .genesis_planner import plan,trial,balance,apocalypse,farming
from .prompt_world import _strict_json
from .storage import ConflictError

def read_pack(path):
    with Path(path).open("rb") as f:raw=f.read(65537)
    return validate(_strict_json(raw.decode("utf-8"),65536))

def read_contract(path):
    with Path(path).open("rb") as f:raw=f.read(16385)
    return validate_contract(_strict_json(raw.decode("utf-8"),16384))

def write_pack(path,pack):
    with Path(path).open("x",encoding="utf-8") as f:json.dump(validate(pack),f,indent=2,sort_keys=True)

def main(argv=None):
    p=argparse.ArgumentParser(prog="evercore genesis")
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("library");q.add_argument("name",choices=("apocalypse","farming"),nargs="?");q.add_argument("--out")
    q=sub.add_parser("plan");q.add_argument("--prompt",required=True);q.add_argument("--backend",choices=("native","offline","ollama","auto"),default="native");q.add_argument("--model",default="qwen3:4b");q.add_argument("--seed",type=int,default=42);q.add_argument("--port",type=int,default=11434);q.add_argument("--timeout",type=int,default=120);q.add_argument("--out",required=True)
    for name in ("requirements","architect"):
        q=sub.add_parser(name);q.add_argument("--prompt",required=True);q.add_argument("--model",default="qwen3:4b");q.add_argument("--seed",type=int,default=42);q.add_argument("--port",type=int,default=11434);q.add_argument("--timeout",type=int,default=120)
        if name=="architect":q.add_argument("--contract",required=True);q.add_argument("--out",required=True)
    q=sub.add_parser("verify-contract");q.add_argument("pack");q.add_argument("contract");q.add_argument("--seed",type=int,default=42)
    for name in ("validate","trial","balance","lab"):
        q=sub.add_parser(name);q.add_argument("pack")
        if name!="validate":q.add_argument("--seed",type=int,default=42);q.add_argument("--days",type=int,default=10)
        if name=="lab":q.add_argument("--seeds",type=int,default=3)
        if name=="balance":q.add_argument("--rule",required=True);q.add_argument("--type",required=True);q.add_argument("--target",required=True,type=int);q.add_argument("--out",required=True)
    for name in ("living-clock","living-agents","autonomous-minds"):
        q=sub.add_parser(name);q.add_argument("pack");q.add_argument("--hours",type=int,default=2);q.add_argument("--out",required=True)
    q=sub.add_parser("navigation");q.add_argument("pack");q.add_argument("--seed",type=int,default=42);q.add_argument("--hours",type=int,default=2);q.add_argument("--out",required=True)
    q=sub.add_parser("create");q.add_argument("db");q.add_argument("pack");q.add_argument("--seed",type=int,default=42)
    for name in ("run","status","watch","export","backup","studio","mind"):
        q=sub.add_parser(name);q.add_argument("db")
        if name=="run":
            amount=q.add_mutually_exclusive_group();amount.add_argument("--days",type=int,default=1);amount.add_argument("--hours",type=int)
        if name=="watch":q.add_argument("--interval",type=int,default=1);q.add_argument("--ticks",type=int,default=0);q.add_argument("--hourly",action="store_true")
        if name in ("export","backup"):q.add_argument("out")
        if name=="studio":q.add_argument("--port",type=int,default=8765)
        if name=="mind":q.add_argument("entity",type=int)
    a=p.parse_args(argv)
    try:
        if a.command=="library":
            if a.name is None:
                if a.out:raise ValueError("Select example to export")
                result={"examples":["apocalypse","farming"]}
            else:
                result=validate({"apocalypse":apocalypse,"farming":farming}[a.name]())
                if a.out:write_pack(a.out,result)
        elif a.command=="plan":
            result=plan(a.prompt,a.backend,a.model,a.seed,a.port,a.timeout);write_pack(a.out,result["pack"])
        elif a.command=="requirements":
            result=extract_contract(a.prompt,a.model,a.seed,a.port,a.timeout)
        elif a.command=="architect":
            result=architect(a.prompt,read_contract(a.contract),a.model,a.seed,a.port,a.timeout)
            if not result["accepted"]:
                print(json.dumps(result,indent=2));return 1
            write_pack(a.out,result["pack"])
        elif a.command=="verify-contract":
            result=verify_contract(read_pack(a.pack),read_contract(a.contract),a.seed)
            if not result["passed"]:
                print(json.dumps(result,indent=2));return 1
        elif a.command in ("validate","trial","balance","lab"):
            pack=read_pack(a.pack)
            if a.command=="validate":result={"valid":True,"pack":pack}
            elif a.command=="trial":result=trial(pack,a.seed,a.days)
            elif a.command=="lab":result=lab(pack,a.seed,a.seeds,a.days)
            else:result=balance(pack,a.rule,a.type,a.target,a.seed,a.days);write_pack(a.out,result["pack"])
        elif a.command in ("living-clock","living-agents","autonomous-minds"):
            upgrade={"living-clock":living_clock,"living-agents":living_agents,"autonomous-minds":autonomous_minds}[a.command]
            result=upgrade(read_pack(a.pack),a.hours);write_pack(a.out,result)
        elif a.command=="navigation":
            result=navigable_world(read_pack(a.pack),a.seed,a.hours);write_pack(a.out,result)
        elif a.command=="studio":
            from .genesis_studio import launch
            launch(a.db,a.port);return 0
        else:
            store=GenesisStore(a.db)
            if a.command=="create":
                w=GenesisWorld(read_pack(a.pack),a.seed);store.create(w);result=w.summary()
            elif a.command=="backup":result=store.backup(a.out)
            else:
                w,rev=store.load()
                if a.command=="run":
                    if a.hours is not None:w.advance_hours(a.hours)
                    else:w.advance(a.days)
                    store.save(w,rev)
                elif a.command=="export":write_pack(a.out,w.spec)
                elif a.command=="mind":print(json.dumps(w.mind_view(a.entity),indent=2));return 0
                elif a.command=="watch":
                    number(a.interval,1,86400,"interval");number(a.ticks,0,365000,"ticks")
                    completed=0
                    try:
                        while not a.ticks or completed<a.ticks:
                            if a.hourly:w.advance_hours()
                            else:w.advance()
                            rev=store.save(w,rev);completed+=1
                            print(json.dumps(w.summary()),flush=True)
                            time.sleep(a.interval)
                    except KeyboardInterrupt:pass
                    return 0
                result=w.summary()
        print(json.dumps(result,indent=2));return 0
    except (ValueError,TypeError,OSError,sqlite3.Error,ConflictError,RecursionError,RuntimeError) as e:
        print(f"evercore genesis: {e}",file=sys.stderr);return 1
