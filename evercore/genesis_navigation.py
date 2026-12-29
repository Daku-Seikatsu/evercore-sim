"""Deterministic, bounded cardinal-grid routes for explicitly navigable worlds."""
from collections import deque
import hashlib

MAX_BLOCKED = 512
MAX_ROADS = 512
MAX_NAV_WORK = 2_500_000  # visited grid cells per simulated day (four edges each)
NEIGHBORS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def group_cells(spec):
    """All possible initial locations, including clamped group spread."""
    return {(x, y) for g in spec["groups"]
            for x in range(max(0,g["x"]-g["spread"]),min(spec["width"]-1,g["x"]+g["spread"])+1)
            for y in range(max(0,g["y"]-g["spread"]),min(spec["height"]-1,g["y"]+g["spread"])+1)}


def generated_terrain(spec, seed):
    """Seeded bounded roads and isolated obstacles outside spawn areas."""
    width,height=spec["width"],spec["height"]
    reserved=group_cells(spec)
    anchors=sorted({(g["x"],g["y"]) for g in spec["groups"]})
    roads=set()
    def key(x,y):
        return hashlib.sha256(f"{seed}:{spec['name']}:{x}:{y}".encode()).digest()
    for i,b in enumerate(anchors):
        if not i:
            roads.add(b);continue
        a=min(anchors[:i],key=lambda a:(abs(a[0]-b[0])+abs(a[1]-b[1]),a))
        x,y=a
        for axis in ((0,1) if key(*b)[0]%2 else (1,0)):
            while (x,y)[axis]!=b[axis]:
                if axis==0:x+=1 if b[0]>x else -1
                else:y+=1 if b[1]>y else -1
                roads.add((x,y))
    roads=set(sorted(roads)[:MAX_ROADS])
    blocked=set()
    candidates=sorted(((x,y) for x in range(1,width-1) for y in range(1,height-1)
                       if (x,y) not in reserved and (x,y) not in roads),key=lambda p:(key(*p),p))
    limit=min(128,width*height//12)
    for x,y in candidates:
        if len(blocked)>=limit:break
        # Single isolated interior obstacles cannot partition the rectangular grid.
        if any((x+dx,y+dy) in blocked for dx in (-1,0,1) for dy in (-1,0,1)):continue
        blocked.add((x,y))
    return {"blocked":[list(p) for p in sorted(blocked)],"roads":[list(p) for p in sorted(roads)]}


class Navigation:
    def __init__(self,spec):
        self.width,self.height=spec["width"],spec["height"]
        self.blocked=frozenset(map(tuple,spec["terrain"]["blocked"]))
        self.roads=frozenset(map(tuple,spec["terrain"]["roads"]))

    def passable(self,p):
        x,y=p
        return 0<=x<self.width and 0<=y<self.height and p not in self.blocked

    def search(self,start,radius):
        """BFS visits at most min(map area, 1+2*r*(r+1)) cells.
        Road-first neighbors break equal-length ties, never trade away reachability.
        """
        distance={start:0};parent={start:None};queue=deque([start])
        while queue:
            x,y=queue.popleft();d=distance[x,y]
            if d>=radius:continue
            adjacent=[(x+dx,y+dy) for dx,dy in NEIGHBORS]
            adjacent.sort(key=lambda p:p not in self.roads)
            for p in adjacent:
                if p in distance or not self.passable(p):continue
                distance[p]=d+1;parent[p]=(x,y);queue.append(p)
        return distance,parent

    @staticmethod
    def path(parent,target):
        if target not in parent:return []
        path=[]
        while target is not None:
            path.append(target);target=parent[target]
        return list(reversed(path))

    def route(self,start,target,radius):
        if start==target:return [start] if self.passable(start) else []
        if abs(start[0]-target[0])+abs(start[1]-target[1])>radius:return []
        return self.path(self.search(start,radius)[1],target)


def navigation_work(spec):
    """Worst-case daily visits, including plan and execution (not UI preview).
    All capacity could belong to the most expensive actor type at each hour.
    """
    if spec.get("schema")!=5:return 0
    from .genesis_minds import movement_choice
    cap=spec["capacity"];area=spec["width"]*spec["height"]
    minds=set(spec["minds"]["types"])
    repeat={r["rule"]:r for r in spec["clock"]["movement"]}
    repeat.update({r["rule"]:r for r in spec["activities"] if r["hours"]})
    daily={r["rule"]:r["hour"] for r in spec["clock"]["daily"]}
    def due(r,h):
        p=repeat.get(r["id"])
        if p:
            elapsed=(h-p["start"])%24
            return elapsed<=(p["end"]-p["start"])%24 and elapsed%p["hours"]==0
        return h==daily.get(r["id"],0)
    def cells(r):
        radius=r["radius"];return min(area,1+2*radius*(radius+1))
    total=0
    for h in range(24):
        plan={};chosen={};other={}
        for r in spec["rules"]:
            approach=sum(e["op"]=="approach" for e in r["effects"])
            if not approach or not due(r,h):continue
            actor=r["actor"];cost=cells(r)
            if actor in minds and movement_choice(r):
                plan[actor]=max(plan.get(actor,0),cost)
                chosen[actor]=max(chosen.get(actor,0),approach*cost)
            else:other[actor]=other.get(actor,0)+approach*cost
        total+=cap*max((plan.get(t,0)+chosen.get(t,0)+other.get(t,0)
                        for t in set(plan)|set(chosen)|set(other)),default=0)
    return total
