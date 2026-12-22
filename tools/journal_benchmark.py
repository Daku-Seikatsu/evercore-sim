"""Compare local snapshot and incremental journal disk footprints and recovery."""
import argparse,json,tempfile,time
from dataclasses import replace
from evercore.systems import offline_systems
from pathlib import Path
from evercore import World,WorldStore,Scenario,TownSpec
from evercore.journal import JournalStore

def run(days,agents,systems=False):
    scenario=Scenario("Journal benchmark",(TownSpec("North",agents//2),TownSpec("South",agents-agents//2)),agents*2)
    if systems:scenario=replace(scenario,systems=offline_systems("space colony",scenario))
    with tempfile.TemporaryDirectory() as directory:
        data={}
        for name in ("snapshot","journal"):
            path=Path(directory)/f"{name}.db";store=JournalStore(path) if name=="journal" else WorldStore(path)
            w=World(scenario);rev=store.create(w)
            start=time.perf_counter()
            for _ in range(days):
                if name=="journal":_,rev=store.append(w,rev,{"op":"advance","days":1})
                else:w.advance();rev=store.save(w,rev)
            elapsed=time.perf_counter()-start;start=time.perf_counter()
            restored=store.load()[0];recovery=time.perf_counter()-start
            assert restored.digest()==w.digest()
            data[name]={"seconds":round(elapsed,4),"load_seconds":round(recovery,4),"bytes":path.stat().st_size,"digest":w.digest()}
        assert data["journal"]["digest"]==data["snapshot"]["digest"]
        return {"days":days,"initial_agents":agents,"systems":systems,**data}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--days",type=int,default=60);p.add_argument("--agents",type=int,default=1000)
    p.add_argument("--systems",action="store_true",help="Enable declarative economy workload")
    a=p.parse_args()
    if not 1<=a.days<=365 or not 10<=a.agents<=5000:p.error("days 1–365, agents 10–5000")
    print(json.dumps(run(a.days,a.agents,a.systems),indent=2))
