"""Command line operations; paths are local and deliberately explicit."""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sqlite3
import sys
import time
from . import World, WorldStore, Scenario, RulePack, __version__
from .storage import ConflictError
from .protocol import serve
from .report import write_report
from .prompt_world import plan_world, read_prompt, DEFAULT_MODEL, DEFAULT_PORT, DEFAULT_TIMEOUT
from .scenario import integer
from .engine import MAX_ADVANCE

def _prompt_options(parser):
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--prompt",help="Describe the fictional world")
    source.add_argument("--prompt-file",help="Read a UTF-8 world description")
    parser.add_argument("--backend",choices=("ollama","offline","auto"),default="ollama",
                        help="Local AI (default), deterministic keywords, or explicitly allow fallback")
    parser.add_argument("--model",default=DEFAULT_MODEL,help="Locally installed Ollama model")
    parser.add_argument("--ollama-port",type=int,default=DEFAULT_PORT,help="Loopback server port")
    parser.add_argument("--timeout",type=int,default=DEFAULT_TIMEOUT,help="Local AI request timeout in seconds")
    parser.add_argument("--systems",action="store_true",help="Enable declarative resources, jobs, faction levies and objectives")
    parser.add_argument("--adventure",action="store_true",help="Enable playable avatar (implies geography)")
    parser.add_argument("--society",action="store_true",help="Enable NPC ambitions, households and governance")
    parser.add_argument("--spatial",action="store_true",help="Generate terrain and spatial journeys")
    parser.add_argument("--trade",action="store_true",help="Enable settlement factions and paid food trade")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--settlements",type=int,help="Override inferred settlement count")
    parser.add_argument("--population",type=int,help="Override inferred initial NPC count")

def _prompt_command(a):
    if a.command=="generate":
        destination=Path(a.db)
        integer(a.days,0,MAX_ADVANCE,"days")
    else:
        destination=Path(a.scenario_out) if a.scenario_out else None
    if destination is not None and (destination.exists() or destination.is_symlink()):
        raise FileExistsError(f"destination already exists: {destination}")
    prompt=read_prompt(a.prompt_file) if a.prompt_file else a.prompt
    plan=plan_world(prompt,backend=a.backend,model=a.model,port=a.ollama_port,
                    timeout=a.timeout,seed=a.seed,settlements=a.settlements,population=a.population,systems=a.systems)
    if a.trade or a.spatial or a.society or a.adventure:
        plan=replace(plan,scenario=replace(plan.scenario,trade_enabled=a.trade,spatial_enabled=a.spatial or a.adventure,society_enabled=a.society,adventure_enabled=a.adventure))
    result=plan.to_dict()
    if a.command=="generate":
        world=plan.create_world(a.days)
        WorldStore(a.db).create(world)
        result["world"]=world.summary()
        result["database"]=a.db
    elif destination is not None:
        with destination.open("x",encoding="utf-8",newline="\n") as file:
            json.dump(plan.scenario.to_dict(),file,indent=2,ensure_ascii=True)
            file.write("\n")
        result["scenario_file"]=str(destination)
    return result

def main(argv=None):
    args=sys.argv[1:] if argv is None else list(argv)
    if args and args[0]=="genesis":
        from .genesis_cli import main as genesis_main
        return genesis_main(args[1:])
    p=argparse.ArgumentParser(prog="evercore",description="Describe a world. Let it live. Prompt-to-World with local AI.")
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="command",required=True)
    plan=sub.add_parser("plan",help="Translate a description into a validated scenario without creating a world")
    _prompt_options(plan); plan.add_argument("--scenario-out",help="Export scenario JSON to a new file")
    generate=sub.add_parser("generate",help="Build and simulate a living world from a description")
    generate.add_argument("db",help="New SQLite world path"); _prompt_options(generate)
    generate.add_argument("--days",type=int,default=365,help="Initial simulated days (default 365)")
    studio=sub.add_parser("studio",help="Launch a local live World Studio"); studio.add_argument("db"); studio.add_argument("--port",type=int,default=8765)
    j=sub.add_parser("journal-init");j.add_argument("db");j.add_argument("source");j.add_argument("--checkpoint-interval",type=int,default=32)
    h=sub.add_parser("host");h.add_argument("db");h.add_argument("--port",type=int,default=8766);h.add_argument("--seconds-per-day",type=int,default=0);h.add_argument("--backup-dir");h.add_argument("--backup-every",type=int,default=300);h.add_argument("--checkpoint-interval",type=int,default=32)
    j=sub.add_parser("journal-backup");j.add_argument("db");j.add_argument("destination")
    init=sub.add_parser("init"); init.add_argument("db"); init.add_argument("--seed",type=int,default=42); init.add_argument("--scenario"); init.add_argument("--rules")
    watch=sub.add_parser("watch"); watch.add_argument("db"); watch.add_argument("--interval",type=int,default=60); watch.add_argument("--ticks",type=int,default=0)
    run=sub.add_parser("run"); run.add_argument("db"); run.add_argument("--days",type=int,default=30)
    catch=sub.add_parser("catch-up"); catch.add_argument("db"); catch.add_argument("--seconds-per-day",type=int,default=60); catch.add_argument("--max-days",type=int,default=365)
    for name in ("backup","migrate"):
        x=sub.add_parser(name); x.add_argument("db"); x.add_argument("destination")
    validate=sub.add_parser("validate-scenario"); validate.add_argument("db",metavar="scenario",help="JSON scenario path")
    validate.add_argument("--rules")
    for name in ("status","chronicle","report","ipc","events","explain","agents","quests","rules","society","systems"):
        x=sub.add_parser(name); x.add_argument("db")
        if name=="society": x.add_argument("--agent",type=int)
        if name=="chronicle": x.add_argument("--limit",type=int,default=10)
        if name=="report": x.add_argument("output")
        if name=="events": x.add_argument("--limit",type=int,default=50)
        if name=="explain": x.add_argument("event",type=int)
        if name in ("agents","quests"):
            x.add_argument("--after",type=int,default=0); x.add_argument("--limit",type=int,default=50)
            x.add_argument("--town",type=int)
        if name=="agents":
            x.add_argument("--role"); x.add_argument("--alive",action="store_true",default=None)
        if name=="quests":
            x.add_argument("--status"); x.add_argument("--kind")
    for name in ("arcs","rumors","dialogue","narrate-arc"):
        x=sub.add_parser(name);x.add_argument("db")
        if name in ("arcs","rumors"):
            x.add_argument("--town",type=int);x.add_argument("--limit",type=int,default=10)
        else:
            if name=="dialogue":
                x.add_argument("actor",type=int);x.add_argument("--topic",default="auto");x.add_argument("--question",default="")
            else: x.add_argument("arc",type=int)
            x.add_argument("--backend",choices=("offline","ollama","auto"),default="offline")
            x.add_argument("--model",default=DEFAULT_MODEL);x.add_argument("--ollama-port",type=int,default=DEFAULT_PORT)
            x.add_argument("--timeout",type=int,default=20)
    a=p.parse_args(argv)
    try:
        if a.command in ("plan","generate"):
            print(json.dumps(_prompt_command(a),indent=2,ensure_ascii=True))
            return 0
        if a.command=="host":
            from .host import launch as host_launch
            host_launch(a.db,a.port,a.seconds_per_day,a.backup_dir,a.backup_every,a.checkpoint_interval);return 0
        if a.command in ("journal-init","journal-backup"):
            from .journal import JournalStore
            if a.command=="journal-init":
                w,_,_=WorldStore(a.source).load();rev=JournalStore(a.db,a.checkpoint_interval).create(w);result={"revision":rev,"day":w.day,"digest":w.digest()}
            else:result=JournalStore(a.db).backup(a.destination)
            print(json.dumps(result,indent=2));return 0
        if a.command=="studio":
            from .studio import launch
            launch(a.db,a.port)
            return 0
        store=WorldStore(a.db)
        if a.command=="init":
            scenario=Scenario.load(a.scenario) if a.scenario else Scenario.demo()
            if a.rules: scenario=replace(scenario,rules=RulePack.load(a.rules))
            w=World(scenario,a.seed)
            store.create(w); result=w.summary()
        elif a.command=="validate-scenario":
            scenario=Scenario.load(a.db)
            if a.rules: scenario=replace(scenario,rules=RulePack.load(a.rules))
            result={"valid":True,"scenario":scenario.to_dict()}
        elif a.command=="backup":
            result=store.backup(a.destination)
        elif a.command=="migrate":
            result=store.migrate(a.destination)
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
            elif a.command=="arcs":result=w.story_arcs(a.limit,a.town)
            elif a.command=="rumors":result=w.rumors(a.town,a.limit)
            elif a.command in ("dialogue","narrate-arc"):
                from .narrative import dialogue_context,arc_context,render
                packet=dialogue_context(w,a.actor,a.topic,a.question) if a.command=="dialogue" else arc_context(w,a.arc)
                result=render(packet,a.backend,a.model,a.ollama_port,a.timeout)
            elif a.command=="status": result=w.summary()
            elif a.command=="systems":result=w.get_systems()
            elif a.command=="society":result=w.get_society() if a.agent is None else w.get_social_agent(a.agent)
            elif a.command=="rules": result=w.scenario.rules.to_dict()
            elif a.command=="agents":
                result=w.query_agents(after=a.after,limit=a.limit,town=a.town,role=a.role,alive=a.alive)
            elif a.command=="quests":
                result=w.query_quests(after=a.after,limit=a.limit,town=a.town,status=a.status,kind=a.kind)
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
