"""Opt-in adjacent settlement factions and paid weekly abstract food trade."""
from dataclasses import dataclass, asdict, fields
from .scenario import integer
from .rules import MAX_FOOD

@dataclass(slots=True)
class Route:
    a: int
    b: int
    trust: int = 0
    volume: int = 0
    last_event: int = 0

def initial_routes(scenario):
    # Chain in scenario order; deterministic, bounded at 31 routes.
    return [Route(i,i+1) for i in range(1,len(scenario.towns))] if scenario.trade_enabled else []

def stance(route):
    return "allied" if route.trust>=30 else "rival" if route.trust<=-30 else "neutral"

def overview(world):
    if not world.routes: return {"enabled":False,"factions":[],"routes":[]}
    return {"enabled":True,
            "factions":[{"id":t.id,"name":t.name,"settlement":t.id} for t in world.towns.values()],
            "routes":[{**asdict(r),"stance":stance(r),"blocked":bool(world.towns[r.a].threat or world.towns[r.b].threat or r.trust<=-30)} for r in world.routes]}

def tick_trade(world,pop):
    if world.day%7: return
    from .engine import MAX_EVENTS
    for r in world.routes:
        if world.geo and r.a in world.geo.shipments: continue
        a,b=world.towns[r.a],world.towns[r.b]
        if len(world.events)>=MAX_EVENTS: raise ValueError("event history limit reached")
        old=r.trust
        causes=[r.last_event]
        if a.threat or b.threat:
            r.trust=max(-100,r.trust-10)
            causes.extend(t.threat_event for t in (a,b) if t.threat)
            if r.trust!=old:
                r.last_event=world._emit("trade_blocked",b.id,causes=causes,summary=f"Road danger strained relations between {a.name} and {b.name}; trust {r.trust}.")
            continue
        # Both directions compete for existing reserves, not newly created goods.
        for seller,buyer in ((a,b),(b,a)):
            reserve=len(pop[seller.id])*world.scenario.rules.quests.donor_keep_days
            deficit=max(0,len(pop[buyer.id])*world.scenario.rules.quests.shortage_days-buyer.food)
            amount=min(max(0,seller.food-reserve),deficit,buyer.treasury,1000,MAX_FOOD-buyer.food,10**12-seller.treasury)
            if r.trust<=-30 or amount<=0: continue
            if world.geo:
                if world.geo.dispatch_trade(world,r,seller,buyer,amount,pop): break
                continue
            seller.food-=amount; buyer.food+=amount
            seller.treasury+=amount; buyer.treasury-=amount
            r.trust=min(100,r.trust+10);r.volume+=amount
            r.last_event=world._emit("trade_completed",buyer.id,causes=(r.last_event,buyer.shortage_event),summary=f"{buyer.name} bought {amount} food from {seller.name} for {amount} gold; trust {r.trust}.")
            break
        else:
            if old<0:
                r.trust=min(0,old+5)
                r.last_event=world._emit("trade_recovery",b.id,causes=causes,summary=f"Safe roads eased tensions between {a.name} and {b.name}; trust {r.trust}.")

def restore_routes(world,raw):
    expected=initial_routes(world.scenario)
    if not isinstance(raw,list) or len(raw)!=len(expected): raise ValueError("invalid route count")
    for base,item in zip(expected,raw):
        if not isinstance(item,dict) or set(item)!={f.name for f in fields(Route)}: raise ValueError("invalid route fields")
        if type(item["a"]) is not int or type(item["b"]) is not int or (item["a"],item["b"])!=(base.a,base.b): raise ValueError("invalid route endpoints")
        base.trust=integer(item["trust"],-100,100,"route trust")
        base.volume=integer(item["volume"],0,10**12,"route volume")
        base.last_event=integer(item["last_event"],0,len(world.events),"route event")
        if base.last_event:
            e=world.events[base.last_event-1]
            if e.kind not in ("trade_completed","trade_blocked","trade_recovery") or e.town not in (base.a,base.b): raise ValueError("invalid route event")
        elif base.volume or base.trust: raise ValueError("missing route event")
    return expected
