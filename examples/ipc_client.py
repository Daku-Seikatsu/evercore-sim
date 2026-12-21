"""Example trusted game host: launch Evercore and inspect a running world.

Run from repository root after creating a database:
    python examples/ipc_client.py copper.db --days 30
The local IPC session is ephemeral; this sample does not mutate the save.
"""
import argparse
import json
import subprocess
import sys

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("db")
    p.add_argument("--days",type=int,default=30,choices=range(1,366),metavar="1..365")
    args=p.parse_args()
    with subprocess.Popen([sys.executable,"-m","evercore","ipc",args.db],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
                          encoding="utf-8") as proc:
        def call(request):
            proc.stdin.write(json.dumps(request)+"\n")
            proc.stdin.flush()
            response=proc.stdout.readline()
            if not response:
                raise RuntimeError("Evercore process closed")
            reply=json.loads(response)
            if not reply.get("ok"):
                raise RuntimeError(reply.get("error","IPC failure"))
            return reply["result"]
        try:
            before=call({"op":"status"})
            after=call({"op":"advance","days":args.days})
            events=call({"op":"events","after":before["events"],"limit":20})
            print(json.dumps({"before":before["day"],"after":after["day"],
                "rule_pack":after["rules"],"new_events":events["events"],
                "next_event_cursor":events["next"],"exhausted":events["exhausted"]},indent=2))
        finally:
            proc.stdin.close()
            proc.wait(timeout=5)
            if proc.returncode:
                raise RuntimeError(f"Evercore exited {proc.returncode}")
if __name__=="__main__":
    main()
