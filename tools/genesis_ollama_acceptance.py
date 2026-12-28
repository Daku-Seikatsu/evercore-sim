"""Actual local inference: accepts only validated novel mechanics, no fallback."""
import argparse
import json
from evercore.genesis_planner import plan,trial
from evercore.genesis import GenesisWorld
from evercore.genesis_lab import lab

def main():
    p=argparse.ArgumentParser();p.add_argument("--model",default="qwen3:4b");p.add_argument("--timeout",type=int,default=300);a=p.parse_args()
    prompt=("Design a tiny original crystal workshop. Use exactly three types: weaver, crystal, lantern. "
            "Each has an integer attribute charge with min 0 max 100; defaults 0, 20, 0 respectively. "
            "One entity of each type at x=1 y=1 with spread 0; grid 8 by 8, capacity 16. "
            "Daily rules: weaver collects 4 charge from crystal using transfer from target, priority 20; "
            "then weaver delivers 2 charge to lantern using transfer from actor, priority 10. "
            "Chance 1000, radius 0, no conditions, no other effects or resources.")
    result=plan(prompt,"ollama",a.model,42,timeout=a.timeout);pack=result["pack"]
    assert result["backend"]=="ollama"
    assert {t["id"] for t in pack["types"]}=={"weaver","crystal","lantern"}
    report=trial(pack,42,10)
    transfer={r["id"] for r in pack["rules"] if any(e["op"]=="transfer" for e in r["effects"])}
    assert transfer.intersection(report["state_changes"]), "No active transfer rule from real model"
    assert report["exact_replay"]
    world=GenesisWorld(pack,42)
    initial={e["type"]:e["attrs"]["charge"] for e in world.entities.values()}
    assert initial=={"weaver":0,"crystal":20,"lantern":0}
    world.advance(4)
    final={e["type"]:e["attrs"]["charge"] for e in world.entities.values()}
    assert final=={"weaver":8,"crystal":4,"lantern":8},final
    crystal_lab=lab(pack,42,3,4)
    assert crystal_lab["exact_replay"]
    assert crystal_lab["runs"][0]["digest"]==world.digest()
    for run in crystal_lab["runs"]:
        stock=next(s for s in run["stocks"] if s["attribute"]=="charge")
        assert stock["initial"]["total"]==stock["final"]["total"]==20
        assert stock["net_change"]==0
        assert transfer.intersection(run["state_changes"])
    print(json.dumps({"case":"crystal multi-seed lab","seed_count":crystal_lab["seed_count"],"stocks":crystal_lab["stock_pressure"],"exact_replay":crystal_lab["exact_replay"]}),flush=True)
    print(json.dumps({"case":"crystal","types":[t["id"] for t in pack["types"]],"active_rules":report["state_changes"],"final":report["final"]},indent=2),flush=True)
    zombie_prompt=("Make a tiny original fictional zombie simulation using three exact entity type identifiers survivor, infected, zombie. "
                   "Start with 8 survivors, 2 infected and 2 zombies together at x=4 y=4, grid 12 by 12, spread zero, capacity 32. "
                   "Write executable rules: zombie contact converts a nearby survivor to infected; infected transforms to zombie on a later tick. "
                   "Zombies can pursue surviving people. Use daily rules and guaranteed chance for this small test. No human disease parameters, no other resources.")
    zombie=plan(zombie_prompt,"ollama",a.model,43,timeout=a.timeout)["pack"]
    assert {"survivor","infected","zombie"} <= {t["id"] for t in zombie["types"]}
    z=trial(zombie,43,8)
    assert z["initial"]["counts"].get("survivor")==8
    assert z["final"]["counts"].get("survivor",0)<8
    assert z["final"]["counts"].get("zombie",0)>2
    assert z["exact_replay"]
    zombie_lab=lab(zombie,43,3,8)
    assert zombie_lab["exact_replay"]
    assert zombie_lab["runs"][0]["digest"]==z["final"]["digest"]
    print(json.dumps({"case":"zombie multi-seed lab","seed_count":zombie_lab["seed_count"],"summary":zombie_lab["summary"],"exact_replay":zombie_lab["exact_replay"]}),flush=True)
    print(json.dumps({"case":"zombie","status":"PASS","initial":z["initial"],"final":z["final"],"active_rules":z["state_changes"]},indent=2),flush=True)
if __name__=="__main__":main()
