"""Generate a genuine v0.9 journal in its own checkout; verify with current engine."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from evercore.journal import JournalStore

BASELINE_SCRIPT = """
import json,sys
from dataclasses import replace
from evercore import World, Scenario, Systems, Resource, Job, Faction, Objective
from evercore.journal import JournalStore
systems=Systems((Resource("ore","Ore",20),Resource("parts","Parts",0)),
    (Job("mine","Mine","farmer","ore"),Job("make","Make","artisan","parts",1,"ore",1)),
    (Faction("union","Union",1,(1,2,3),"parts",1,2),),
    (Objective("goal","Goal","parts",10),))
w=World(replace(Scenario.demo(),systems=systems))
store=JournalStore(sys.argv[1],3)
rev=store.create(w)
for _ in range(5):_,rev=store.append(w,rev,{"op":"advance","days":1})
saved=w.digest()
w.advance(4)
print(json.dumps({"revision":rev,"saved_digest":saved,"future_digest":w.digest()}))
"""

def main():
    p=argparse.ArgumentParser()
    p.add_argument("baseline",type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"legacy.db"
        result=subprocess.run([sys.executable,"-c",BASELINE_SCRIPT,str(path)],
                              cwd=args.baseline.resolve(),text=True,capture_output=True,check=True,timeout=60)
        expected=json.loads(result.stdout)
        w,revision=JournalStore(path,3).load()
        assert (revision,w.digest())==(expected["revision"],expected["saved_digest"])
        w.advance(4)
        assert w.digest()==expected["future_digest"]
        print(json.dumps({"revision":revision,"legacy_replay":"exact","future_replay":"exact","digest":w.digest()}))

if __name__=="__main__":main()
