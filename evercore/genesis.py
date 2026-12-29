"""Genesis: bounded, deterministic, data-only simulation mechanics.

Independent from the legacy World/save schema. No code execution or model calls.
"""
from copy import deepcopy
import hashlib
import json
import re
from collections import Counter

MAX_TYPES = 16
MAX_ENTITIES = 1024
MAX_RULES = 24
MAX_EVENTS = 2048
MAX_DAY = 365000
MAX_BATCH = 100
MAX_WORK = 4_000_000
OPS = ("add", "set", "transfer", "approach", "wander", "disperse", "convert", "spawn", "remove", "emit")
CMP = {"eq": lambda a,b:a==b, "ne":lambda a,b:a!=b, "lt":lambda a,b:a<b,
       "le":lambda a,b:a<=b, "gt":lambda a,b:a>b, "ge":lambda a,b:a>=b}

def number(v, lo, hi, name):
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError(f"{name} must be integer in {lo}..{hi}")
    return v

def shape(v, keys, name):
    if not isinstance(v, dict) or set(v)!=set(keys.split()):
        raise ValueError(f"Invalid {name} fields")
    return v

def ident(v):
    if not isinstance(v,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,23}",v):
        raise ValueError("Invalid identifier")
    return v

def label(v):
    if not isinstance(v,str) or not v.strip() or len(v)>100 or not all(c.isprintable() for c in v):
        raise ValueError("Invalid label")
    return v

def array(v, lo, hi):
    if not isinstance(v,list) or not lo<=len(v)<=hi:
        raise ValueError(f"Expected array with {lo}..{hi} entries")
    return v

def canonical(v):
    return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)

def interaction_work(spec):
    """Worst-case quadratic scans, including each crowd-dispersal effect."""
    return sum(bool(r["target"]) + sum(e["op"] == "disperse" for e in r["effects"])
               for r in spec["rules"])


def validate(spec):
    """Validate all references, domains and action semantics before execution."""
    shape(spec,"schema name width height capacity types groups rules","mechanics pack")
    number(spec["schema"],1,1,"schema"); label(spec["name"])
    for k in ("width","height"): number(spec[k],2,64,k)
    cap=number(spec["capacity"],1,MAX_ENTITIES,"capacity")
    types={}
    for t in array(spec["types"],1,MAX_TYPES):
        shape(t,"id label attributes","type"); name=ident(t["id"]); label(t["label"])
        if name in types: raise ValueError("Duplicate type")
        attrs={}
        for a in array(t["attributes"],0,12):
            shape(a,"id min max default","attribute"); k=ident(a["id"])
            if k in attrs: raise ValueError("Duplicate attribute")
            lo=number(a["min"],-1000000,1000000,"min")
            hi=number(a["max"],lo,1000000,"max")
            number(a["default"],lo,hi,"default"); attrs[k]=a
        types[name]=attrs
    def kind(k):
        if not isinstance(k,str) or k not in types: raise ValueError("Unknown entity type")
        return types[k]
    count=0
    for g in array(spec["groups"],1,32):
        shape(g,"type count x y spread","initial group"); kind(g["type"])
        count+=number(g["count"],1,cap,"count")
        number(g["x"],0,spec["width"]-1,"x"); number(g["y"],0,spec["height"]-1,"y")
        number(g["spread"],0,16,"spread")
    if count>cap: raise ValueError("Initial population exceeds capacity")
    seen=set()
    for r in array(spec["rules"],1,MAX_RULES):
        shape(r,"id label actor target radius interval chance priority conditions effects","rule")
        key=ident(r["id"]); label(r["label"])
        if key in seen: raise ValueError("Duplicate rule")
        seen.add(key); actor=kind(r["actor"]); target=r["target"]
        if not isinstance(target,str): raise ValueError("Invalid target")
        target_attrs=kind(target) if target else None
        def attrs(side):
            if side=="actor": return actor
            if side=="target" and target_attrs is not None: return target_attrs
            raise ValueError("Target reference requires a target type")
        def field(side,key):
            if not isinstance(key,str) or key not in attrs(side): raise ValueError("Unknown attribute")
            return attrs(side)[key]
        number(r["radius"],0,16,"radius"); number(r["interval"],1,365,"interval")
        number(r["chance"],0,1000,"chance"); number(r["priority"],0,100,"priority")
        for c in array(r["conditions"],0,8):
            shape(c,"side attr cmp value","condition")
            field(c["side"],c["attr"])
            if not isinstance(c["cmp"],str) or c["cmp"] not in CMP: raise ValueError("Unknown comparison")
            number(c["value"],-1000000,1000000,"condition value")
        for e in array(r["effects"],1,4):
            shape(e,"op side attr value type","effect")
            op=e["op"]; side=e["side"]; attrs(side)
            if not isinstance(op,str) or op not in OPS: raise ValueError("Unknown operation")
            value=number(e["value"],-1000000,1000000,"effect value")
            if op in ("add","set","transfer"):
                a=field(side,e["attr"])
                if op=="set": number(value,a["min"],a["max"],"set value")
                if op=="transfer":
                    other=field("target" if side=="actor" else "actor",e["attr"])
                    if min(a["min"],other["min"])<0: raise ValueError("Transfer needs nonnegative stocks")
                    number(value,1,1000000,"transfer amount")
                if e["type"]!="": raise ValueError("Unused type must be empty")
            else:
                if e["attr"]!="" or value!=0: raise ValueError("Unused effect fields must be empty/zero")
                if op in ("spawn","convert"): kind(e["type"])
                elif e["type"]!="": raise ValueError("Unused type must be empty")
                if op=="approach" and target_attrs is None: raise ValueError("Approach requires target")
                if op in ("emit","disperse") and side!="actor": raise ValueError("Emit/disperse uses actor")
        # Removing/converting a subject invalidates subsequent field references.
        for e in r["effects"][:-1]:
            if e["op"] in ("convert","remove"): raise ValueError("Convert/remove must be final effect")
    # Worst-case target scans are bounded independently of actual populations.
    if cap*cap*interaction_work(spec)>MAX_WORK:
        raise ValueError("Target-search work budget exceeded; reduce capacity or interaction rules")
    return deepcopy(spec)

class GenesisWorld:
    def __init__(self,spec,seed=42):
        self._spec=validate(spec)
        self.seed=number(seed,0,2**63-1,"seed")
        self.day=0; self.next_id=1; self.next_event=1; self.entities={}; self.events=[]
        # Bounded, transient telemetry: one counter per rule, never persisted.
        self._activity=None
        self._last_activity={"active_rules":{},"state_changes":{}}
        self._types={t["id"]:t for t in self._spec["types"]}
        for g in self._spec["groups"]:
            for _ in range(g["count"]):
                n=self.next_id; spread=g["spread"]
                x=g["x"]+self._roll(n,"initial_x",2*spread+1)-spread
                y=g["y"]+self._roll(n,"initial_y",2*spread+1)-spread
                self._spawn(g["type"],x,y)

    @property
    def spec(self): return deepcopy(self._spec)

    @property
    def last_activity(self):
        """Detached event counts from the last successful advance batch."""
        return deepcopy(self._last_activity)

    def _roll(self,n,salt,mod):
        # Hash-based randomness avoids platform-specific RNG state and wall clock.
        return int.from_bytes(hashlib.sha256(f"{self.seed}:{self.day}:{n}:{salt}".encode()).digest()[:8],"big")%mod

    def _position(self,x,y):
        return max(0,min(self._spec["width"]-1,x)),max(0,min(self._spec["height"]-1,y))

    def _defaults(self,kind):
        return {a["id"]:a["default"] for a in self._types[kind]["attributes"]}

    def _spawn(self,kind,x,y):
        if len(self.entities)>=self._spec["capacity"]: return None
        n=self.next_id; self.next_id+=1; x,y=self._position(x,y)
        self.entities[n]={"id":n,"type":kind,"x":x,"y":y,"attrs":self._defaults(kind),"last":0}
        return self.entities[n]

    def _event(self,r,actor,target,changed,parents):
        eid=self.next_event; self.next_event+=1
        if self._activity is not None:
            active,state_changes=self._activity
            active[r["id"]]+=1
            if changed:state_changes[r["id"]]+=1
        self.events.append({"id":eid,"day":self.day,"rule":r["id"],"label":r["label"],
                            "actor":actor["id"],"target":target["id"] if target else 0,
                            "parents":sorted(set(parents)-{0}),"changes":changed})
        for n in {actor["id"],target["id"] if target else 0}|{c["id"] for c in changed}:
            if n in self.entities: self.entities[n]["last"]=eid
        # Bounded history. Drop stale pointers and prune parents to retained evidence.
        if len(self.events)>MAX_EVENTS*2:
            self._trim()

    def _trim(self):
        if len(self.events)<=MAX_EVENTS:return
        self.events=self.events[-MAX_EVENTS:]; floor=self.events[0]["id"]
        for event in self.events: event["parents"]=[p for p in event["parents"] if p>=floor]
        for e in self.entities.values():
            if e["last"]<floor: e["last"]=0

    @staticmethod
    def _holds(conditions,side,e):
        return all(CMP[c["cmp"]](e["attrs"][c["attr"]],c["value"]) for c in conditions if c["side"]==side)

    def _apply(self,r,a,b):
        before={e["id"]:deepcopy(e) for e in (a,b) if e is not None}
        spawned=[]; emitted=False
        for effect in r["effects"]:
            op=effect["op"]; e=a if effect["side"]=="actor" else b
            other=b if effect["side"]=="actor" else a
            attr=effect["attr"]; v=effect["value"]
            if op in ("add","set","transfer"):
                limits=next(l for l in self._types[e["type"]]["attributes"] if l["id"]==attr)
                old=e["attrs"][attr]
                if op=="transfer":
                    dest=next(l for l in self._types[other["type"]]["attributes"] if l["id"]==attr)
                    moved=min(v,old-limits["min"],dest["max"]-other["attrs"][attr])
                    e["attrs"][attr]-=moved; other["attrs"][attr]+=moved
                else: e["attrs"][attr]=max(limits["min"],min(limits["max"],v if op=="set" else old+v))
            elif op=="approach":
                dx=other["x"]-e["x"]; dy=other["y"]-e["y"]
                if dx: e["x"]+=1 if dx>0 else -1
                elif dy: e["y"]+=1 if dy>0 else -1
            elif op=="wander":
                dx,dy=((0,1),(0,-1),(1,0),(-1,0))[self._roll(e["id"],r["id"],4)]
                e["x"],e["y"]=self._position(e["x"]+dx,e["y"]+dy)
            elif op=="disperse":
                # Authored, opt-in pressure relief. Never displace another agent
                # or prohibit legitimate contact for transfer/conversion.
                counts=Counter((n["x"],n["y"]) for n in self.entities.values()
                               if n["type"]==e["type"])
                here=(e["x"],e["y"])
                if counts[here]>=2:
                    candidates=sorted({self._position(here[0]+dx,here[1]+dy)
                                      for dx,dy in ((0,1),(0,-1),(1,0),(-1,0))}
                                      - {here})
                    best=min((counts[pos] for pos in candidates),default=counts[here])
                    if best<counts[here]:
                        choices=[pos for pos in candidates if counts[pos]==best]
                        e["x"],e["y"]=choices[self._roll(e["id"],r["id"]+"_disperse",len(choices))]
            elif op=="convert":
                e["type"]=effect["type"]; e["attrs"]=self._defaults(e["type"])
            elif op=="spawn":
                new=self._spawn(effect["type"],e["x"],e["y"])
                if new: spawned.append(new["id"])
            elif op=="remove": del self.entities[e["id"]]
            elif op=="emit": emitted=True
        changes=[]
        for n,old in before.items():
            new=self.entities.get(n)
            if new!=old: changes.append({"id":n,"before":old,"after":deepcopy(new)})
        for n in spawned: changes.append({"id":n,"before":None,"after":deepcopy(self.entities[n])})
        if changes or emitted: self._event(r,a,b,changes,[old["last"] for old in before.values()])

    def _day(self):
        self.day+=1
        # Snapshot cohort for each day. Spawned/converted entities can act next day
        # only in their original type; one successful rule per actor per priority.
        cohort={n:e["type"] for n,e in self.entities.items()}
        occupied=set(); converted=set()
        for r in sorted(self._spec["rules"],key=lambda r:(-r["priority"],r["id"])):
            if self.day%r["interval"]: continue
            ids=list(self.entities)
            for n in ids:
                a=self.entities.get(n)
                if not a or n in converted or cohort.get(n)!=r["actor"] or a["type"]!=r["actor"]:continue
                if (n,r["priority"]) in occupied or not self._holds(r["conditions"],"actor",a):continue
                if self._roll(n,r["id"],1000)>=r["chance"]:continue
                b=None
                if r["target"]:
                    best=None
                    for m in ids:
                        e=self.entities.get(m)
                        if not e or m==n or e["type"]!=r["target"]:continue
                        distance=abs(e["x"]-a["x"])+abs(e["y"]-a["y"])
                        if distance>r["radius"] or not self._holds(r["conditions"],"target",e):continue
                        if best is None or (distance,m)<best:best=(distance,m);b=e
                    if b is None: continue
                self._apply(r,a,b);occupied.add((n,r["priority"]))
                for effect in r["effects"]:
                    if effect["op"]=="convert":converted.add(n if effect["side"]=="actor" else b["id"])
        self._trim()

    def advance(self,days=1):
        number(days,1,MAX_BATCH,"days"); number(self.day+days,1,MAX_DAY,"final day")
        if days*self._spec["capacity"]**2*max(1,interaction_work(self._spec))>MAX_WORK*4:
            raise ValueError("Advance work budget exceeded; use smaller batches")
        # Copy mutable state; failed batches must not partially advance.
        old=(self.day,self.next_id,self.next_event,deepcopy(self.entities),deepcopy(self.events))
        active,state_changes=Counter(),Counter()
        self._activity=(active,state_changes)
        try:
            for _ in range(days):self._day()
        except Exception:
            self.day,self.next_id,self.next_event,self.entities,self.events=old;raise
        finally:
            self._activity=None
        self._last_activity={"active_rules":dict(active),"state_changes":dict(state_changes)}
        return self.summary()

    def snapshot(self):
        return deepcopy({"format":"evercore-genesis-1","spec":self._spec,"seed":self.seed,"day":self.day,
                         "next_id":self.next_id,"next_event":self.next_event,
                         "entities":list(self.entities.values()),"events":self.events})

    def digest(self):return hashlib.sha256(canonical(self.snapshot()).encode()).hexdigest()

    def summary(self):
        return {"name":self._spec["name"],"day":self.day,"counts":dict(Counter(e["type"] for e in self.entities.values())),
                "population":len(self.entities),"events":self.next_event-1,"digest":self.digest()}

    @classmethod
    def restore(cls,snapshot):
        shape(snapshot,"format spec seed day next_id next_event entities events","snapshot")
        if snapshot["format"]!="evercore-genesis-1":raise ValueError("Unknown Genesis save format")
        w=cls(snapshot["spec"],snapshot["seed"])
        w.day=number(snapshot["day"],0,MAX_DAY,"day")
        w.next_id=number(snapshot["next_id"],1,2**63-1,"next entity")
        w.next_event=number(snapshot["next_event"],1,2**63-1,"next event")
        w.entities={}
        def entity(e):
            shape(e,"id type x y attrs last","entity"); n=number(e["id"],1,w.next_id-1,"id")
            if not isinstance(e["type"],str) or e["type"] not in w._types:raise ValueError("Unknown entity")
            number(e["x"],0,w._spec["width"]-1,"x");number(e["y"],0,w._spec["height"]-1,"y")
            fields={a["id"]:a for a in w._types[e["type"]]["attributes"]}
            if not isinstance(e["attrs"],dict) or set(e["attrs"])!=set(fields):raise ValueError("Invalid attributes")
            for k,a in fields.items():number(e["attrs"][k],a["min"],a["max"],k)
            number(e["last"],0,w.next_event-1,"last")
            return n
        previous=0
        for e in array(snapshot["entities"],0,w._spec["capacity"]):
            n=entity(e)
            if n<=previous:raise ValueError("Unordered or duplicate entity")
            w.entities[n]=deepcopy(e);previous=n
        events=array(snapshot["events"],0,MAX_EVENTS)
        known=set(); previous_day=0; rules={r["id"]:r["label"] for r in w._spec["rules"]}
        for i,e in enumerate(events):
            shape(e,"id day rule label actor target parents changes","event")
            number(e["id"],w.next_event-len(events)+i,w.next_event-len(events)+i,"event id")
            number(e["day"],max(1,previous_day),w.day,"event day");previous_day=e["day"]
            if not isinstance(e["rule"],str) or rules.get(e["rule"])!=e["label"]:raise ValueError("Unknown event rule")
            number(e["actor"],1,w.next_id-1,"actor");number(e["target"],0,w.next_id-1,"target")
            parents=array(e["parents"],0,2)
            if any(type(p) is not int or p not in known for p in parents) or parents!=sorted(set(parents)):raise ValueError("Invalid causal parents")
            known.add(e["id"]); changed=set()
            for c in array(e["changes"],0,6):
                shape(c,"id before after","change")
                n=number(c["id"],1,w.next_id-1,"change id")
                if n in changed or (c["before"] is None and c["after"] is None):raise ValueError("Invalid change")
                changed.add(n)
                for side in ("before","after"):
                    if c[side] is not None and entity(c[side])!=n:raise ValueError("Mismatched change")
        if any(e["last"] and e["last"] not in known for e in w.entities.values()):raise ValueError("Invalid last event")
        if not events and w.next_event!=1:raise ValueError("Missing event history")
        if len(events)!=min(w.next_event-1,MAX_EVENTS):raise ValueError("Invalid retained history length")
        w.events=deepcopy(events);return w
