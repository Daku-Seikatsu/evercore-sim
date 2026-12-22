"""Actual local inference: accepts only validated novel mechanics, no fallback."""
import argparse
import json
from evercore.genesis_planner import plan,trial

def main():
    p=argparse.ArgumentParser();p.add_argument("--model",default="qwen3:4b");p.add_argument("--timeout",type=int,default=300);a=p.parse_args()
    prompt=("Design an original tiny crystal workshop. Crystal stores start with charge, "
            "weavers collect that charge from nearby stores, and lanterns receive it from weavers. "
            "Use three different custom entity types, a conserved nonnegative charge attribute, "
            "and daily transfer effects, with entities initially at the same grid position. "
            "Make the simulation change actual charge stocks; no weather, food or unrelated mechanics.")
    result=plan(prompt,"ollama",a.model,42,timeout=a.timeout);pack=result["pack"]
    assert result["backend"]=="ollama"
    assert len(pack["types"])>=3
    report=trial(pack,42,10)
    transfer={r["id"] for r in pack["rules"] if any(e["op"]=="transfer" for e in r["effects"])}
    assert transfer.intersection(report["state_changes"]), "No active transfer rule from real model"
    assert report["exact_replay"]
    print(json.dumps({"case":"crystal","types":[t["id"] for t in pack["types"]],"active_rules":report["state_changes"],"final":report["final"]},indent=2))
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
    print(json.dumps({"case":"zombie","status":"PASS","initial":z["initial"],"final":z["final"],"active_rules":z["state_changes"]},indent=2))
if __name__=="__main__":main()
