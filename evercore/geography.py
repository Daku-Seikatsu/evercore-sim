"""Deterministic integer-grid geography, travel and physical trade contracts.

Terrain is reconstructed from seed, not stored in a snapshot. Canonical travel
records contain only bounded IDs, dates and escrow; paths are derived.
"""
from dataclasses import dataclass, asdict, fields
import heapq
import random
from math import isqrt
from .scenario import integer
from .rules import MAX_FOOD

WIDTH, HEIGHT = 48, 32
STEP = 12  # grid edges per simulated day
COST = {".":1,"f":2,"h":4,"~":6}  # river crossings are abstract fords
MAX_MARKERS=1000

@dataclass(slots=True)
class Shipment:
    route: int
    seller: int
    buyer: int
    actor: int
    start: int
    cargo: int
    event: int
    delivered: bool = False
    arrived: int = 0

@dataclass(slots=True)
class Expedition:
    actor: int
    town: int
    start: int
    event: int

class Geography:
    def __init__(self,scenario,seed):
        rng=random.Random(seed ^ 0x43A956B7)
        # Coarse noise produces connected woods/hills rather than independent pixels.
        noise=[[rng.randrange(100) for _ in range(13)] for _ in range(9)]
        river=WIDTH//2
        grid=[]
        for y in range(HEIGHT):
            river=max(8,min(WIDTH-9,river+rng.choice((-1,0,0,1))))
            row=[]
            for x in range(WIDTH):
                a,b=x//4,y//4; u,v=x%4,y%4
                n=(noise[b][a]*(4-u)*(4-v)+noise[b][a+1]*u*(4-v)+noise[b+1][a]*(4-u)*v+noise[b+1][a+1]*u*v)//16
                row.append("~" if x==river else "h" if n>=75 else "f" if n>=46 else ".")
            grid.append(row)
        count=len(scenario.towns)
        cols=min(8,max(2,isqrt(count*2))); rows=(count+cols-1)//cols
        self.towns={}
        for i in range(count):
            x=(2*(i%cols)+1)*WIDTH//(2*cols)
            y=(2*(i//cols)+1)*HEIGHT//(2*rows)
            grid[y][x]="."
            self.towns[i+1]=(x,y)
        self.grid=tuple("".join(row) for row in grid)
        self.paths={}
        self.sites={}
        occupied=set(self.towns.values())
        for tid,(x,y) in self.towns.items():
            candidates=[(a,b) for b in range(max(0,y-4),min(HEIGHT,y+5)) for a in range(max(0,x-4),min(WIDTH,x+5))
                        if (a,b) not in occupied and self.grid[b][a]!="~"]
            site=max(candidates,key=lambda p:(abs(p[0]-x)+abs(p[1]-y),p))
            self.sites[tid]=site;occupied.add(site)
        self.shipments={}
        self.expeditions={}
        self.discovered={}

    def path(self,start,end):
        key=(start,end)
        if key in self.paths: return self.paths[key]
        scores={start:0}; parents={}; queue=[(0,0,start)]
        while queue:
            _,g,p=heapq.heappop(queue)
            if g!=scores[p]: continue
            if p==end:
                result=[p]
                while result[-1]!=start: result.append(parents[result[-1]])
                result=tuple(reversed(result))
                # Only bounded town/site endpoints are cached by engine callers.
                if len(self.paths)<2048: self.paths[key]=result
                return result
            x,y=p
            for nx,ny in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if not (0<=nx<WIDTH and 0<=ny<HEIGHT): continue
                q=(nx,ny);n=g+COST[self.grid[ny][nx]]
                if n<scores.get(q,10**9):
                    scores[q]=n;parents[q]=p
                    heapq.heappush(queue,(n+abs(nx-end[0])+abs(ny-end[1]),n,q))
        raise ValueError("No route")

    def route(self,a,b): return self.path(self.towns[a],self.towns[b])
    def quest_path(self,w,q):
        a=self.towns[w.adventure.location if w.adventure and w.adventure.quest==q.id else w.agents[q.agent].town];b=self.towns[q.town]
        if q.kind=="relief":
            p=self.towns[q.donor]
            return self.path(a,p)+self.path(p,b)[1:]
        return self.path(a,b)

    @staticmethod
    def duration(path): return max(1,(len(path)-1+STEP-1)//STEP)
    @staticmethod
    def position(path,days): return path[min(len(path)-1,max(0,days)*STEP)]

    def busy(self): return {s.actor for s in self.shipments.values()}|set(self.expeditions)
    def activity(self,aid):
        if aid in self.expeditions: return "exploring"
        for s in self.shipments.values():
            if aid==s.actor: return "returning" if s.delivered else "caravan"
        return "quest"
    def quest_ready(self,w,q):
        return w.day-w.events[q.accepted-1].day>=self.duration(self.quest_path(w,q))

    def snapshot(self):
        return {"shipments":[asdict(s) for _,s in sorted(self.shipments.items())],
                "expeditions":[asdict(e) for _,e in sorted(self.expeditions.items())],
                "discovered":[[k,v] for k,v in sorted(self.discovered.items())]}

    def dispatch_trade(self,w,route,seller,buyer,amount,pop):
        busy=self.busy()|{w.quests[q].agent for q in w._active.values() if w.quests[q].agent}
        if w.adventure: busy |= w.adventure.reserved()
        people=[a for a in pop[seller.id] if a.alive and a.role=="merchant" and a.id not in busy and a.age>=16]
        if not people: return False
        actor=min(people,key=lambda a:a.id)
        event=w._emit("caravan_departed",seller.id,(actor.id,),(route.last_event,buyer.shortage_event),
                      f"{actor.name} departed {seller.name} carrying {amount} food for {buyer.name}.")
        seller.food-=amount;buyer.treasury-=amount
        self.shipments[route.a]=Shipment(route.a,seller.id,buyer.id,actor.id,w.day,amount,event)
        return True

    def tick(self,w,pop):
        # Advance deliveries already in transit; reserve cargo and payment until arrival.
        for rid,s in sorted(tuple(self.shipments.items())):
            r=w.routes[rid-1];a=w.agents[s.actor];buyer=w.towns[s.buyer];seller=w.towns[s.seller]
            path=self.route(s.seller,s.buyer);duration=self.duration(path);elapsed=w.day-s.start
            if not a.alive:
                if not s.delivered:
                    if seller.food+s.cargo>MAX_FOOD or buyer.treasury+s.cargo>10**12: continue
                    seller.food+=s.cargo;buyer.treasury+=s.cargo
                    w._emit("caravan_cancelled",seller.id,causes=(s.event,),summary=f"The caravan from {seller.name} was cancelled; escrow returned.")
                del self.shipments[rid];continue
            if not s.delivered and elapsed>=duration:
                if buyer.food+s.cargo>MAX_FOOD or seller.treasury+s.cargo>10**12:
                    continue # keep escrow, never silently lose cargo
                buyer.food+=s.cargo;seller.treasury+=s.cargo
                r.volume+=s.cargo;r.trust=min(100,r.trust+10)
                r.last_event=w._emit("trade_completed",buyer.id,(s.actor,),(s.event,r.last_event),
                    f"{a.name}'s caravan reached {buyer.name}, delivering {s.cargo} food; trust {r.trust}.")
                s.cargo=0;s.delivered=True;s.arrived=w.day
            if s.delivered and w.day-s.arrived>=duration: del self.shipments[rid]
        for aid,e in sorted(tuple(self.expeditions.items())):
            if not w.agents[aid].alive: del self.expeditions[aid];continue
            path=self.path(self.towns[e.town],self.sites[e.town]);duration=self.duration(path);elapsed=w.day-e.start
            if elapsed>=duration and e.town not in self.discovered:
                self.discovered[e.town]=w._emit("site_discovered",e.town,(aid,),(e.event,),f"{w.agents[aid].name} charted a landmark near {w.towns[e.town].name}.")
            if elapsed>=duration*2: del self.expeditions[aid]
        # One bounded exploration per settlement, only unassigned adventurers.
        if w.day%7==1:
            busy=self.busy()|{w.quests[q].agent for q in w._active.values() if w.quests[q].agent}
            if w.adventure: busy |= w.adventure.reserved()
            for tid,people in pop.items():
                if tid in self.discovered or any(e.town==tid for e in self.expeditions.values()): continue
                choices=[a for a in people if a.role=="adventurer" and a.age>=16 and a.id not in busy]
                if not choices: continue
                a=min(choices,key=lambda a:a.id)
                event=w._emit("exploration_started",tid,(a.id,),(),f"{a.name} set out from {w.towns[tid].name} to chart a nearby landmark.")
                self.expeditions[a.id]=Expedition(a.id,tid,w.day,event)

    def marker(self,w,a):
        if w.adventure and w.adventure.actor==a.id: return w.adventure.marker(w)
        for s in self.shipments.values():
            if s.actor==a.id:
                path=self.route(s.seller,s.buyer);d=self.duration(path);elapsed=w.day-s.start
                pos=self.position(path,elapsed) if not s.delivered else self.position(tuple(reversed(path)),max(0,w.day-s.arrived))
                return (*pos,"caravan" if not s.delivered else "returning")
        if a.id in self.expeditions:
            e=self.expeditions[a.id];path=self.path(self.towns[e.town],self.sites[e.town]);d=self.duration(path);elapsed=w.day-e.start
            pos=self.position(path,elapsed) if elapsed<=d else self.position(tuple(reversed(path)),elapsed-d)
            return (*pos,"exploring")
        for qid in w._active.values():
            q=w.quests[qid]
            if q.agent==a.id:
                return (*self.position(self.quest_path(w,q),w.day-w.events[q.accepted-1].day),"quest travel")
        x,y=self.towns[a.town]
        # Deterministic daily work/rest location within the settlement's catchment.
        if a.action.startswith("work:"):
            dx=((a.id*7+w.day)%5)-2;dy=((a.id*11+w.day*3)%5)-2
            nx,ny=max(0,min(WIDTH-1,x+dx)),max(0,min(HEIGHT-1,y+dy))
            if self.grid[ny][nx]!="~": x,y=nx,ny
        return x,y,a.action

    def footprints(self,population):
        # Population-derived occupied land, not a building-construction simulation.
        used=set(self.towns.values());result={}
        for tid,(x,y) in self.towns.items():
            candidates=[(a,b) for b in range(max(0,y-3),min(HEIGHT,y+4)) for a in range(max(0,x-3),min(WIDTH,x+4))
                        if (a,b) not in used and self.grid[b][a]!="~"]
            candidates.sort(key=lambda p:(abs(p[0]-x)+abs(p[1]-y),p))
            size=min(25,max(1,(len(population[tid])+19)//20))
            tiles=[(x,y),*candidates[:size-1]]
            used.update(tiles);result[tid]=tiles
        return result

    def view(self,w):
        population=w._residents(); footprints=self.footprints(population)
        active=self.busy()|{w.quests[q].agent for q in w._active.values() if w.quests[q].agent}
        if w.adventure: active |= w.adventure.reserved()
        chosen=[w.agents[i] for i in sorted(active,key=lambda i:(not (w.adventure and i==w.adventure.actor),i)) if w.agents[i].alive]
        chosen.extend(a for a in w.agents.values() if a.alive and a.id not in active and len(chosen)<MAX_MARKERS)
        markers=[]
        for a in chosen[:MAX_MARKERS]:
            x,y,activity=self.marker(w,a)
            markers.append({"id":a.id,"name":a.name,"x":x,"y":y,"activity":activity,"town":a.town})
        return {"width":WIDTH,"height":HEIGHT,"terrain":self.grid,
                "towns":[{"id":i,"x":p[0],"y":p[1],"size":max(1,isqrt(len(population[i]))),"footprint":footprints[i]} for i,p in self.towns.items()],
                "roads":[{"a":i,"b":i+1,"path":self.route(i,i+1)} for i in range(1,len(self.towns))],
                "sites":[{"town":i,"x":p[0],"y":p[1],"event":self.discovered.get(i,0)} for i,p in self.sites.items()],
                "agents":markers,"marker_limit":MAX_MARKERS,
                "cargo":sum(s.cargo for s in self.shipments.values())}

def restore_geography(w,raw):
    g=Geography(w.scenario,w.seed)
    if not isinstance(raw,dict) or set(raw)!={"shipments","expeditions","discovered"}: raise ValueError("Invalid geography state")
    def records(items,cls,limit):
        if not isinstance(items,list) or len(items)>limit: raise ValueError("Invalid travel records")
        for i in items:
            if not isinstance(i,dict) or set(i)!={f.name for f in fields(cls)}: raise ValueError("Invalid travel fields")
            yield cls(**i)
    actors=set()
    def actor_event(aid,event,kind,tid,start):
        integer(aid,1,len(w.agents),"traveler");integer(event,1,len(w.events),"journey event");integer(start,0,w.day,"start")
        e=w.events[event-1]
        if aid in actors or e.kind!=kind or e.actors!=(aid,) or e.town!=tid or e.day!=start: raise ValueError("Invalid journey origin")
        actors.add(aid)
    for s in records(raw["shipments"],Shipment,len(w.routes)):
        integer(s.route,1,len(w.routes),"route");r=w.routes[s.route-1]
        if type(s.seller) is not int or type(s.buyer) is not int or {s.seller,s.buyer}!={r.a,r.b} or s.route in g.shipments: raise ValueError("Invalid shipment route")
        actor_event(s.actor,s.event,"caravan_departed",s.seller,s.start)
        integer(s.cargo,0,1000,"cargo")
        integer(s.arrived,0,w.day,"arrival")
        if (s.delivered and s.arrived<s.start+g.duration(g.route(s.seller,s.buyer))) or (not s.delivered and s.arrived): raise ValueError("Invalid arrival")
        if type(s.delivered) is not bool or s.delivered!=(s.cargo==0) or w.agents[s.actor].town!=s.seller: raise ValueError("Invalid shipment escrow")
        g.shipments[s.route]=s
    for e in records(raw["expeditions"],Expedition,len(w.towns)):
        integer(e.town,1,len(w.towns),"town")
        actor_event(e.actor,e.event,"exploration_started",e.town,e.start)
        if w.agents[e.actor].town!=e.town or any(v.town==e.town for v in g.expeditions.values()): raise ValueError("Invalid expedition")
        g.expeditions[e.actor]=e
    if not isinstance(raw["discovered"],list) or len(raw["discovered"])>len(w.towns): raise ValueError("Invalid discoveries")
    for item in raw["discovered"]:
        if not isinstance(item,(list,tuple)) or len(item)!=2: raise ValueError("Invalid discovery")
        tid,event=item;integer(tid,1,len(w.towns),"town");integer(event,1,len(w.events),"event")
        e=w.events[event-1]
        if tid in g.discovered or e.kind!="site_discovered" or e.town!=tid or len(e.causes)!=1 or w.events[e.causes[0]-1].kind!="exploration_started" or w.events[e.causes[0]-1].town!=tid: raise ValueError("Invalid discovery event")
        g.discovered[tid]=event
    if actors & {q.agent for q in w.quests.values() if q.status=="accepted"}: raise ValueError("Double assigned traveler")
    return g
