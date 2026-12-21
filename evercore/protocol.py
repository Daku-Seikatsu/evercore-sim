"""Versioned local JSONL IPC adapter. No HTTP listener or remote authentication."""
import json
from .scenario import integer
MAX_LINE = 8192

def dispatch(world, request):
    if not isinstance(request, dict) or not isinstance(request.get("op"), str):
        raise ValueError("expected a request object with op")
    op = request["op"]
    allowed = {"status":{"op"}, "political_action":{"op","command"}, "systems":{"op"}, "transfer_resource":{"op","source","target","resource","amount"}, "arcs":{"op","limit","town"}, "rumors":{"op","limit","town"}, "dialogue":{"op","actor","topic","question"}, "narrate_arc":{"op","arc"}, "adventure":{"op"}, "adventure_action":{"op","command"}, "advance":{"op","days"}, "events":{"op","after","limit","town","kind","quest"},
               "agents":{"op","after","limit","town","role","alive"},
               "quests":{"op","after","limit","town","status","kind"},
               "agent":{"op","id"},"quest":{"op","id"},"rules":{"op"},"society":{"op"},"social_agent":{"op","id"},
               "explain":{"op","event","limit"}, "chronicle":{"op","limit"}, "transfer_food":{"op","source","target","amount"}}
    if op not in allowed or set(request)-allowed[op]:
        raise ValueError("unsupported operation or fields")
    if op=="adventure": return world.get_adventure()
    if op=="adventure_action": return world.adventure_action(request.get("command"))
    if op=="arcs": return world.story_arcs(request.get("limit",10),request.get("town"))
    if op=="rumors": return world.rumors(request.get("town"),request.get("limit",12))
    if op=="dialogue": return world.dialogue(request.get("actor"),request.get("topic","auto"),request.get("question",""))
    if op=="narrate_arc": return world.narrate_arc(request.get("arc"))
    if op=="political_action":return world.political_action(request.get("command"))
    if op=="systems":return world.get_systems()
    if op=="transfer_resource":return {"event":world.transfer_resource(request.get("source"),request.get("target"),request.get("resource"),request.get("amount"))}
    if op=="status": return world.summary()
    if op=="advance": return world.advance(integer(request.get("days",1),1,365,"days"))
    if op=="explain": return world.explain(request.get("event"),request.get("limit",100))
    if op=="transfer_food": return {"event":world.transfer_food(request.get("source"),request.get("target"),request.get("amount"))}
    if op=="chronicle": return world.chronicle(request.get("limit",10))
    if op=="agent": return world.get_agent(request.get("id"))
    if op=="quest": return world.get_quest(request.get("id"))
    if op=="society":return world.get_society()
    if op=="social_agent":return world.get_social_agent(request.get("id"))
    if op=="rules": return world.scenario.rules.to_dict()
    filters={k:v for k,v in request.items() if k!="op"}
    if op=="agents": return world.query_agents(**filters)
    if op=="quests": return world.query_quests(**filters)
    page=world.query_events(**filters)
    # Backwards-compatible "events" key with additive exhausted flag.
    return {"events":page["items"],"next":page["next"],"exhausted":page["exhausted"]}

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
