"""Reproducible benchmark; run from the repository root with python -m tools.benchmark."""
import argparse
import json
import platform
import time
from evercore import World, Scenario, TownSpec

p=argparse.ArgumentParser()
p.add_argument("--days",type=int,default=36500)
p.add_argument("--agents",type=int,default=70)
p.add_argument("--seed",type=int,default=42)
a=p.parse_args()
if not 15<=a.agents<=10000: p.error("agents must be 15–10000")
if a.agents==70: scenario=Scenario.demo()
else:
    n=a.agents//3
    scenario=Scenario("Benchmark",(TownSpec("North",n),TownSpec("South",n),TownSpec("East",a.agents-2*n)),min(a.agents*2,10000))
w=World(scenario,a.seed)
start=time.perf_counter(); w.advance(a.days); elapsed=time.perf_counter()-start
restored=World.restore(w.snapshot())
print(json.dumps({"python":platform.python_version(),"platform":platform.platform(),"seed":a.seed,"starting_agents":a.agents,
                  "days":a.days,"seconds":round(elapsed,4),"days_per_second":round(a.days/elapsed,1),
                  "digest":w.digest(),"snapshot_verified":w.digest()==restored.digest(),"summary":w.summary()},indent=2))
