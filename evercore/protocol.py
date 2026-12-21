"""Versioned local JSONL IPC adapter. No HTTP listener or remote authentication."""
import json
from dataclasses import asdict
from .scenario import integer
MAX_LINE = 8192

def dispatch(world, request):
    if not isinstance(request, dict) or not isinstance(request.get("op"), str):
        raise ValueError("expected a request object with op")
    op = request["op"]
    allowed = {"status":{"op"}, "advance":{"op","days"}, "events":{"op","after","limit"},
               "explain":{"op","event","limit"}, "chronicle":{"op","limit"}, "transfer_food":{"op","source","target","amount"}}
    if op not in allowed or set(request)-allowed[op]:
        raise ValueError("unsupported operation or fields")
    if op=="status": return world.summary()
    if op=="advance": return world.advance(integer(request.get("days",1),1,365,"days"))
    if op=="explain": return world.explain(request.get("event"),request.get("limit",100))
    if op=="transfer_food": return {"event":world.transfer_food(request.get("source"),request.get("target"),request.get("amount"))}
    if op=="chronicle": return world.chronicle(request.get("limit",10))
    after=integer(request.get("after",0),0,len(world.events),"after")
    limit=integer(request.get("limit",50),1,100,"limit")
    return {"events":[asdict(e) for e in world.events[after:after+limit]],"next":min(after+limit,len(world.events))}

def serve(world, source, target):
    """Binary input, text output. EOF exits. Oversized lines terminate session."""
    while True:
        line=source.readline(MAX_LINE+1)
        if not line: return
        if len(line)>MAX_LINE:
            target.write('{"ok":false,"error":"request too large"}\n')
            target.flush()
            return
        try:
            data=dispatch(world,json.loads(line))
            reply={"ok":True,"version":1,"result":data}
        except (ValueError,TypeError,RecursionError):
            reply={"ok":False,"version":1,"error":"invalid request"}
        target.write(json.dumps(reply,ensure_ascii=True,allow_nan=False)+"\n")
        target.flush()
