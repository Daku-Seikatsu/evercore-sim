"""Read-only, cursor-based host observations.

Bounded scanning matters when a host filters a very large world history. IDs
are immutable; a cursor advances across examined records, even on empty pages.
"""
from dataclasses import asdict
from .scenario import integer, label, ROLES
MAX_PAGE = 100
MAX_SCAN = 5000

def _page(records, after, limit, predicate):
    last=len(records)
    cursor=integer(after,0,last,"after")
    limit=integer(limit,1,MAX_PAGE,"limit")
    stop=min(last,cursor+MAX_SCAN)
    items=[]
    while cursor < stop and len(items)<limit:
        cursor+=1
        obj=records[cursor] if isinstance(records,dict) else records[cursor-1]
        if predicate(obj):
            items.append(asdict(obj))
    return {"items":items,"next":cursor,"exhausted":cursor==last}

def _town(world,town):
    return None if town is None else integer(town,1,len(world.towns),"town")

def agents(world,after=0,limit=50,town=None,role=None,alive=None):
    town=_town(world,town)
    if role is not None and role not in ROLES:
        raise ValueError("unknown role")
    if alive is not None and type(alive) is not bool:
        raise ValueError("alive must be boolean")
    page=_page(world.agents,after,limit,lambda a: (town is None or a.town==town)
        and (role is None or a.role==role) and (alive is None or a.alive==alive))
    if world.systems and world.scenario.systems.specialties:
        for item in page["items"]:item["specialty"]=world.systems.specialty(world.agents[item["id"]])
    return page

def quests(world,after=0,limit=50,town=None,status=None,kind=None):
    from .engine import KINDS,TERMINAL
    town=_town(world,town)
    if status is not None and status not in ("open","accepted",*TERMINAL):
        raise ValueError("unknown quest status")
    from .challenges import definitions
    if kind is not None and kind not in (*KINDS,*definitions(world.scenario)):
        raise ValueError("unknown quest kind")
    return _page(world.quests,after,limit,lambda q:(town is None or q.town==town)
        and (status is None or q.status==status) and (kind is None or q.kind==kind))

def events(world,after=0,limit=50,town=None,kind=None,quest=None):
    town=_town(world,town)
    if kind is not None: label(kind,"kind")
    if quest is not None: integer(quest,1,len(world.quests),"quest ID")
    return _page(world.events,after,limit,lambda e:(town is None or e.town==town)
        and (kind is None or e.kind==kind) and (quest is None or e.quest==quest))

def agent(world,id):
    return asdict(world.agents[integer(id,1,len(world.agents),"agent ID")])

def quest(world,id):
    return asdict(world.quests[integer(id,1,len(world.quests),"quest ID")])
