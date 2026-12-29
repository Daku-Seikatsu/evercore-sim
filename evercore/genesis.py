"""Genesis: bounded, deterministic, data-only simulation mechanics.

Independent from the legacy World/save schema. No code execution or model calls.
"""
from copy import deepcopy
import hashlib
import json
import re
from collections import Counter
from .genesis_activity import activity_kind, activity_view, contact_pair, CONTACT_KINDS
from .genesis_minds import (TRAITS, MAX_MEMORY, MAX_RELATIONS, MAX_CONTACTS, AFFINITY,
                            GOAL_STATUS, new_mind, idle_goal, routine, movement_choice,
                            preference, target_order, remember)

from .genesis_navigation import (Navigation, MAX_BLOCKED, MAX_ROADS, MAX_NAV_WORK,
                                 group_cells, generated_terrain, navigation_work)

MAX_TYPES = 16
MAX_ENTITIES = 1024
MAX_RULES = 24
MAX_EVENTS = 2048
MAX_DAY = 365000
MAX_BATCH = 100
MAX_WORK = 4_000_000
HOURS_PER_DAY = 24
MOVEMENT_OPS = ("approach", "wander", "disperse")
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

def _movement_repeats(entry):
    return ((entry["end"]-entry["start"])%HOURS_PER_DAY)//entry["hours"]+1

def interaction_work(spec):
    """Worst-case quadratic scans per day, including each repeated movement."""
    clock=spec.get("clock",{})
    repeats={e["rule"]:_movement_repeats(e) for e in clock.get("movement",[])}
    repeats.update({e["rule"]:_movement_repeats(e) for e in spec.get("activities",[]) if e["hours"]})
    scans=sum(repeats.get(r["id"],1)*(bool(r["target"])+sum(e["op"]=="disperse" for e in r["effects"]))
              for r in spec["rules"])
    # Bound repeated solo work as well in new packs, without changing schema 1.
    base=max(scans,max(repeats.values(),default=0))
    if spec.get("schema") in (4,5):
        # One additional linear planning/validation pass and bounded memory
        # housekeeping. Controlled target scans replace, not duplicate, the
        # original scans. Charge linear work in capacity-squared budget units.
        linear=24+4*sum(repeats.get(r["id"],1) for r in spec["rules"])
        return base+(linear+spec["capacity"]-1)//spec["capacity"]
    return base

def _pure_movement(rule):
    return rule["interval"]==1 and all(e["op"] in MOVEMENT_OPS for e in rule["effects"])

def _validate_clock(clock,rules):
    shape(clock,"movement daily","clock")
    by_id={r["id"]:r for r in rules};seen=set()
    for key in ("movement","daily"):
        for entry in array(clock[key],0,MAX_RULES):
            shape(entry,"rule hours start end" if key=="movement" else "rule hour","clock schedule")
            rid=ident(entry["rule"])
            if rid not in by_id or rid in seen:raise ValueError("Unknown or duplicate scheduled rule")
            seen.add(rid)
            if key=="movement":
                if not _pure_movement(by_id[rid]):raise ValueError("Hourly schedule requires a daily pure movement rule")
                number(entry["hours"],1,HOURS_PER_DAY,"movement hours")
                number(entry["start"],0,23,"movement start hour")
                number(entry["end"],0,23,"movement end hour")
            else:number(entry["hour"],0,23,"daily hour")

def living_clock(spec,hours=2):
    """Build a new pack, never mutate an old save or accelerate non-movement effects."""
    number(hours,1,HOURS_PER_DAY,"movement hours")
    pack=validate(spec)
    if pack["schema"]!=1:raise ValueError("Pack already has a living clock; edit its schedule")
    pack["schema"]=2
    pack["clock"]={"movement":[{"rule":r["id"],"hours":hours,"start":0,"end":23}
                               for r in pack["rules"] if _pure_movement(r)],"daily":[]}
    return validate(pack)


def living_agents(spec,hours=2):
    """Opt-in activity metadata around real single-effect rules, never new inferred rules."""
    number(hours,1,HOURS_PER_DAY,"movement hours")
    pack=validate(spec)
    if pack["schema"]>=3:raise ValueError("Pack already has Living Agents; edit its schedules")
    if pack["schema"]==1:pack=living_clock(pack,hours)
    daily={e["rule"] for e in pack["clock"]["daily"]}
    pack["schema"]=3
    pack["activities"]=[]
    for r in pack["rules"]:
        kind=activity_kind(r)
        if not kind:continue
        # Only the explicitly opted-in, typed combat/aid/talk cadence changes.
        # All stock, transformation, production and mixed rules stay daily.
        phase={"combat":1,"conversation":2,"aid":3,"recovery":3}
        hourly=kind in phase and r["interval"]==1 and r["id"] not in daily
        pack["activities"].append({"rule":r["id"],"kind":kind,"hours":4 if hourly else 0,
                                   "start":phase[kind] if hourly else 0,"end":23})
    return validate(pack)


def autonomous_minds(spec,hours=2):
    """Explicit new pack upgrade; select rule actors rather than inventing NPCs."""
    number(hours,1,HOURS_PER_DAY,"movement hours")
    pack=validate(spec)
    if pack["schema"]>=4:raise ValueError("Pack already has Autonomous Minds")
    if pack["schema"]<3:pack=living_agents(pack,hours)
    # Static solo production is not a personality by default. Include movement,
    # targeted interactions and conversion actors; otherwise expose passive
    # authored actors for explicit review. Users can edit the type allowlist.
    eligible={r["actor"] for r in pack["rules"]
              if any(e["op"] in MOVEMENT_OPS+("convert","emit") and e["side"]=="actor" for e in r["effects"])
              or r["target"]}
    if not eligible:eligible={r["actor"] for r in pack["rules"]}
    pack["schema"]=4
    pack["minds"]={"types":[t["id"] for t in pack["types"] if t["id"] in eligible]}
    return validate(pack)

def navigable_world(spec, seed=42, hours=2):
    """Create a new explicitly routed schema 5 pack; never migrate a live save."""
    number(seed,0,2**63-1,"terrain seed");number(hours,1,24,"movement hours")
    pack=validate(spec)
    if pack["schema"]==5:raise ValueError("Pack already has navigation")
    if pack["schema"]<4:pack=autonomous_minds(pack,hours)
    pack["schema"]=5;pack["terrain"]=generated_terrain(pack,seed)
    return validate(pack)


def _validate_terrain(spec):
    terrain=shape(spec["terrain"],"blocked roads","terrain")
    sets={}
    for key,limit in (("blocked",MAX_BLOCKED),("roads",MAX_ROADS)):
        cells=set()
        for cell in array(terrain[key],0,min(limit,spec["width"]*spec["height"])):
            array(cell,2,2)
            x=number(cell[0],0,spec["width"]-1,"terrain x")
            y=number(cell[1],0,spec["height"]-1,"terrain y")
            if (x,y) in cells:raise ValueError("Duplicate terrain cell")
            cells.add((x,y))
        sets[key]=cells
    if sets["blocked"] & sets["roads"]:raise ValueError("Blocked road cell")
    if sets["blocked"] & group_cells(spec):raise ValueError("Blocked initial spawn area")


def _validate_activities(spec):
    rules={r["id"]:r for r in spec["rules"]}
    daily={e["rule"] for e in spec["clock"]["daily"]}
    movement={e["rule"] for e in spec["clock"]["movement"]}
    seen=set()
    for entry in array(spec["activities"],0,MAX_RULES):
        shape(entry,"rule kind hours start end","activity schedule")
        rid=ident(entry["rule"])
        if rid in seen or rid not in rules or rid in movement:raise ValueError("Unknown or duplicate activity rule")
        seen.add(rid)
        kind=activity_kind(rules[rid])
        if kind is None or entry["kind"]!=kind:raise ValueError("Activity must match a supported single-effect rule")
        hours=number(entry["hours"],0,HOURS_PER_DAY,"activity hours")
        number(entry["start"],0,23,"activity start hour");number(entry["end"],0,23,"activity end hour")
        if hours:
            if kind not in ("combat","conversation","aid","recovery") or rules[rid]["interval"]!=1 or rid in daily:
                raise ValueError("Only explicit daily single-effect combat, recovery, aid or conversation can repeat hourly")
        elif entry["start"]!=0 or entry["end"]!=23:
            raise ValueError("Daily activity uses start 0 and end 23; set its daily hour in clock")



def validate(spec):
    """Validate all references, domains and action semantics before execution."""
    if not isinstance(spec,dict):raise ValueError("Invalid mechanics pack fields")
    schema=spec.get("schema")
    extra=" clock activities minds terrain" if type(schema) is int and schema==5 else " clock activities minds" if type(schema) is int and schema==4 else " clock activities" if type(schema) is int and schema==3 else " clock" if type(schema) is int and schema==2 else ""
    shape(spec,"schema name width height capacity types groups rules"+extra,"mechanics pack")
    number(schema,1,5,"schema"); label(spec["name"])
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
    if schema>=2:_validate_clock(spec["clock"],spec["rules"])
    if schema>=3:_validate_activities(spec)
    if schema>=4:
        shape(spec["minds"],"types","minds")
        allowed=array(spec["minds"]["types"],1,MAX_TYPES);seen_minds=set()
        for t in allowed:
            kind(t)
            if t in seen_minds:raise ValueError("Duplicate autonomous type")
            seen_minds.add(t)
    if schema==5:
        _validate_terrain(spec)
        if navigation_work(spec)>MAX_NAV_WORK:raise ValueError("Navigation work budget exceeded; reduce capacity or approach schedules")
    # Worst-case target scans per full day (including substeps) remain bounded.
    if cap*cap*interaction_work(spec)>MAX_WORK:
        raise ValueError("Target-search work budget exceeded; reduce capacity or interaction rules")
    return deepcopy(spec)

class GenesisWorld:
    def __init__(self,spec,seed=42):
        self._spec=validate(spec)
        self.seed=number(seed,0,2**63-1,"seed")
        self.day=0; self.hour=0; self.next_id=1; self.next_event=1; self.entities={}; self.events=[]
        self.hourly=self._spec["schema"]>=2
        self.living_agents=self._spec["schema"]>=3
        self.autonomous=self._spec["schema"]>=4
        self.navigation=Navigation(self._spec) if self._spec["schema"]==5 else None
        self._nav_work=navigation_work(self._spec)
        self._mind_types=set(self._spec.get("minds",{}).get("types",[]))
        self._minds={}
        clock=self._spec.get("clock",{})
        self._movement={e["rule"]:e for e in clock.get("movement",[])}
        self._daily_hours={e["rule"]:e["hour"] for e in clock.get("daily",[])}
        self._activities={e["rule"]:e for e in self._spec.get("activities",[])}
        self._activity_hours={rid:e for rid,e in self._activities.items() if e["hours"]}
        self._rules=sorted(self._spec["rules"],key=lambda r:(-r["priority"],r["id"]))
        self._rules_by_id={r["id"]:r for r in self._rules}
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
        stamp=f"{self.seed}:{self.day}:{n}:{salt}"
        if self.hourly and self.hour:stamp+=f":hour:{self.hour}"
        return int.from_bytes(hashlib.sha256(stamp.encode()).digest()[:8],"big")%mod

    def _position(self,x,y):
        return max(0,min(self._spec["width"]-1,x)),max(0,min(self._spec["height"]-1,y))

    def _defaults(self,kind):
        return {a["id"]:a["default"] for a in self._types[kind]["attributes"]}

    def _spawn(self,kind,x,y):
        if len(self.entities)>=self._spec["capacity"]: return None
        n=self.next_id; self.next_id+=1; x,y=self._position(x,y)
        self.entities[n]={"id":n,"type":kind,"x":x,"y":y,"attrs":self._defaults(kind),"last":0}
        if kind in self._mind_types:self._minds[n]=new_mind(self.seed,n,self.day*24+self.hour)
        return self.entities[n]

    def _event(self,r,actor,target,changed,parents,before):
        eid=self.next_event; self.next_event+=1
        if self._activity is not None:
            active,state_changes=self._activity
            active[r["id"]]+=1
            if changed:state_changes[r["id"]]+=1
        event={"id":eid,"day":self.day,"rule":r["id"],"label":r["label"],
               "actor":actor["id"],"target":target["id"] if target else 0,
               "parents":sorted(set(parents)-{0}),"changes":changed}
        if self.hourly:event["hour"]=self.hour
        if self.living_agents:
            event["participants"]=({"actor":before[actor["id"]],"target":before[target["id"]] if target else None}
                                   if r["id"] in self._activities else None)
        self.events.append(event)
        if self.autonomous and r["id"] in self._activities:
            remember(self._minds,event,self._activities[r["id"]]["kind"])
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
                if self.navigation:
                    path=self.navigation.route((e["x"],e["y"]),(other["x"],other["y"]),r["radius"])
                    if len(path)>1:e["x"],e["y"]=path[1]
                else:
                    dx=other["x"]-e["x"]; dy=other["y"]-e["y"]
                    if dx: e["x"]+=1 if dx>0 else -1
                    elif dy: e["y"]+=1 if dy>0 else -1
            elif op=="wander":
                dx,dy=((0,1),(0,-1),(1,0),(-1,0))[self._roll(e["id"],r["id"],4)]
                if self.navigation:
                    directions=((0,1),(0,-1),(1,0),(-1,0));start=directions.index((dx,dy))
                    for i in range(4):
                        ox,oy=directions[(start+i)%4];pos=(e["x"]+ox,e["y"]+oy)
                        if self.navigation.passable(pos):e["x"],e["y"]=pos;break
                else:e["x"],e["y"]=self._position(e["x"]+dx,e["y"]+dy)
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
                    if self.navigation:candidates=[p for p in candidates if self.navigation.passable(p)]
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
        if self.autonomous:
            for n,old in before.items():
                current=self.entities.get(n)
                if current is None or current["type"] not in self._mind_types:
                    self._minds.pop(n,None)
                elif n not in self._minds:
                    self._minds[n]=new_mind(self.seed,n,self.day*24+self.hour)
                elif old["type"]!=current["type"]:
                    self._minds[n]["goal"]=idle_goal(self.day*24+self.hour)
        if changes or emitted: self._event(r,a,b,changes,[old["last"] for old in before.values()],before)

    def _day(self):
        self.day+=1
        self._execute(r for r in self._rules if self.day%r["interval"]==0)

    def _hour_due(self,r):
        movement=self._movement.get(r["id"]) or self._activity_hours.get(r["id"])
        if movement is not None:
            elapsed=(self.hour-movement["start"])%HOURS_PER_DAY
            return elapsed<=(movement["end"]-movement["start"])%HOURS_PER_DAY and elapsed%movement["hours"]==0
        hour=self._daily_hours.get(r["id"],0)
        # A daily rule belongs to the day ending at the next midnight, or
        # the day that just ended at 00:00. Every 24h it can execute at most once.
        return self.hour==hour and (self.day+bool(hour))%r["interval"]==0

    def _tick_hour(self):
        self.hour+=1
        if self.hour==HOURS_PER_DAY:self.hour=0;self.day+=1
        due=[r for r in self._rules if self._hour_due(r)]
        if due:self._execute(due)

    def _movement_plan(self,rules):
        """Preselect one due movement for each controlled actor; keep all other effects."""
        chosen={};scores={};due_types=set();unreachable={};unreachable_scores={}
        # One bounded distance search per actor/type per tick, reused across
        # every approach candidate of that actor. Immutable terrain, snapshot positions.
        nav_radii={}
        if self.navigation:
            for r in rules:
                if r["actor"] in self._mind_types and movement_choice(r) and any(e["op"]=="approach" for e in r["effects"]):
                    nav_radii[r["actor"]]=max(nav_radii.get(r["actor"],0),r["radius"])
        distances={}
        stamp=self.day*24+self.hour
        positions=Counter((e["type"],e["x"],e["y"]) for e in self.entities.values())
        for r in rules:
            if r["actor"] not in self._mind_types or not movement_choice(r):continue
            due_types.add(r["actor"])
            for n,a in self.entities.items():
                if a["type"]!=r["actor"] or n not in self._minds:continue
                if not self._holds(r["conditions"],"actor",a) or self._roll(n,r["id"],1000)>=r["chance"]:continue
                mind=self._minds[n];b=None;best=None
                if r["target"]:
                    routed=bool(self.navigation and any(f["op"]=="approach" for f in r["effects"]))
                    if routed and n not in distances:
                        distances[n]=self.navigation.search((a["x"],a["y"]),nav_radii[a["type"]])[0]
                    blocked=None;blocked_order=None
                    for m,e in self.entities.items():
                        if m==n or e["type"]!=r["target"]:continue
                        distance=abs(e["x"]-a["x"])+abs(e["y"]-a["y"])
                        if distance>r["radius"] or not self._holds(r["conditions"],"target",e):continue
                        if routed:
                            route_distance=distances[n].get((e["x"],e["y"]))
                            if route_distance is None or route_distance>r["radius"]:
                                order=target_order(self.seed,n,mind,r,m,distance)
                                if blocked_order is None or order<blocked_order:blocked_order=order;blocked=m
                                continue
                            distance=route_distance
                        # An arrived agent can stay at its authored destination.
                        order=target_order(self.seed,n,mind,r,m,distance)
                        if best is None or order<best:best=order;b=e
                    if b is None:
                        if blocked is not None:
                            score=preference(self.seed,mind,r,blocked,self.hour)
                            if n not in unreachable_scores or score>unreachable_scores[n]:
                                unreachable_scores[n]=score;unreachable[n]=(r["id"],blocked)
                        continue
                if all(f["op"]=="disperse" for f in r["effects"]):
                    x,y=a["x"],a["y"];kind=a["type"];here=positions[kind,x,y]
                    if here<2 or not any(positions[(kind,*self._position(x+dx,y+dy))]<here
                                         and (not self.navigation or self.navigation.passable((x+dx,y+dy)))
                                         for dx,dy in ((0,1),(0,-1),(1,0),(-1,0))):continue
                target=b["id"] if b else 0
                score=preference(self.seed,mind,r,target,self.hour)
                if n not in scores or score>scores[n]:
                    scores[n]=score;chosen[n]=(r["id"],target)
        # Keep the previous decision on hours with no scheduled movement. A
        # due hour without any eligible movement explicitly reports idle.
        for n,a in self.entities.items():
            if a["type"] not in due_types or n not in self._minds:continue
            r=chosen.get(n) or unreachable.get(n)
            self._minds[n]["goal"]={"rule":r[0],"target":r[1],"status":"blocked","stamp":stamp} if r else idle_goal(stamp)
        return chosen

    def _execute(self,rules):
        # Snapshot cohort per scheduled tick. Spawned/converted entities can act
        # at the next tick; one successful rule per actor per priority.
        if self.autonomous:rules=list(rules)
        cohort={n:e["type"] for n,e in self.entities.items()}
        planned=self._movement_plan(rules) if self.autonomous else {}
        occupied=set(); converted=set()
        for r in rules:
            ids=list(self.entities)
            for n in ids:
                a=self.entities.get(n)
                if not a or n in converted or cohort.get(n)!=r["actor"] or a["type"]!=r["actor"]:continue
                controlled=self.autonomous and n in self._minds and movement_choice(r)
                if controlled and (n not in planned or planned[n][0]!=r["id"]):continue
                if (n,r["priority"]) in occupied or not self._holds(r["conditions"],"actor",a):continue
                if self._roll(n,r["id"],1000)>=r["chance"]:continue
                b=None
                if controlled and r["target"]:
                    # Recheck the chosen participant after earlier rules; never
                    # act on stale/unavailable targets or do a second full scan.
                    b=self.entities.get(planned[n][1])
                    if (b is None or b["type"]!=r["target"] or b["id"]==n
                        or abs(b["x"]-a["x"])+abs(b["y"]-a["y"])>r["radius"]
                        or not self._holds(r["conditions"],"target",b)):continue
                elif r["target"]:
                    best=None
                    social=self.autonomous and n in self._minds and self._activities.get(r["id"],{}).get("kind")=="conversation"
                    for m in ids:
                        e=self.entities.get(m)
                        if not e or m==n or e["type"]!=r["target"]:continue
                        distance=abs(e["x"]-a["x"])+abs(e["y"]-a["y"])
                        if distance>r["radius"] or not self._holds(r["conditions"],"target",e):continue
                        # Autonomous conversation partners are chosen from the
                        # same eligible nearest group, with affinity/personality
                        # breaking equal-distance ties. No contact effect is skipped.
                        order=target_order(self.seed,n,self._minds[n],r,m,distance) if social else (distance,m)
                        if best is None or order<best:best=order;b=e
                    if b is None: continue
                origin=(a["x"],a["y"]) if controlled else None
                self._apply(r,a,b);occupied.add((n,r["priority"]))
                if controlled:
                    status="moved" if origin!=(a["x"],a["y"]) else "stationary"
                    if (self.navigation and status=="stationary" and b and any(f["op"]=="approach" for f in r["effects"])
                        and (a["x"],a["y"])!=(b["x"],b["y"])):status="blocked"
                    self._minds[n]["goal"]["status"]=status
                for effect in r["effects"]:
                    if effect["op"]=="convert":converted.add(n if effect["side"]=="actor" else b["id"])
        self._trim()

    def advance(self,days=1):
        number(days,1,MAX_BATCH,"days")
        if self.hourly:return self.advance_hours(days*HOURS_PER_DAY)
        number(self.day+days,1,MAX_DAY,"final day")
        return self._advance_batch(days,days,self._day)

    def advance_hours(self,hours=1):
        if not self.hourly:raise ValueError("This pack uses the original daily clock")
        number(hours,1,MAX_BATCH*HOURS_PER_DAY,"hours")
        number(self.day*HOURS_PER_DAY+self.hour+hours,1,MAX_DAY*HOURS_PER_DAY,"final hour")
        return self._advance_batch(hours,(hours+HOURS_PER_DAY-1)//HOURS_PER_DAY,self._tick_hour)

    def _advance_batch(self,steps,budget_days,tick):
        if budget_days*self._spec["capacity"]**2*max(1,interaction_work(self._spec))>MAX_WORK*4:
            raise ValueError("Advance work budget exceeded; use smaller batches")
        if budget_days*self._nav_work>MAX_NAV_WORK*4:
            raise ValueError("Navigation batch work budget exceeded; use smaller batches")
        # Copy mutable state; failed batches must not partially advance the clock.
        old=(self.day,self.hour,self.next_id,self.next_event,deepcopy(self.entities),deepcopy(self.events),deepcopy(self._minds))
        active,state_changes=Counter(),Counter()
        self._activity=(active,state_changes)
        try:
            for _ in range(steps):tick()
        except Exception:
            self.day,self.hour,self.next_id,self.next_event,self.entities,self.events,self._minds=old;raise
        finally:
            self._activity=None
        self._last_activity={"active_rules":dict(active),"state_changes":dict(state_changes)}
        return self.summary()

    def snapshot(self):
        data={"format":f"evercore-genesis-{self._spec['schema']}",
              "spec":self._spec,"seed":self.seed,"day":self.day,
              "next_id":self.next_id,"next_event":self.next_event,
              "entities":list(self.entities.values()),"events":self.events}
        if self.hourly:data["hour"]=self.hour
        if self.autonomous:data["minds"]=[self._minds[n] for n in sorted(self._minds)]
        return deepcopy(data)

    def digest(self):return hashlib.sha256(canonical(self.snapshot()).encode()).hexdigest()

    def summary(self):
        result={"name":self._spec["name"],"day":self.day,"counts":dict(Counter(e["type"] for e in self.entities.values())),
                "population":len(self.entities),"events":self.next_event-1,"digest":self.digest()}
        if self.hourly:result["hour"]=self.hour
        return result

    def mind_summaries(self):
        """Bounded light observations; relationships and memories fetched on selection."""
        return [{"id":n,"traits":deepcopy(m["traits"]),"routine":routine(m,self.hour),
                 "shift":m["shift"],"goal":deepcopy(m["goal"]),"contacts":len(m["relations"])}
                for n,m in sorted(self._minds.items())]

    def mind_view(self,n):
        number(n,1,self.next_id-1,"entity id")
        if n not in self._minds:raise ValueError("Entity has no autonomous mind")
        mind=deepcopy(self._minds[n]);mind["routine"]=routine(mind,self.hour)
        mind["attributes"]=deepcopy(self.entities[n]["attrs"])
        if self.navigation:
            g=mind["goal"];a=self.entities[n];b=self.entities.get(g["target"]);r=self._rules_by_id.get(g["rule"])
            route={"status":"no destination","cells":[]}
            if b and r and r["actor"]==a["type"] and r["target"]==b["type"] and any(f["op"]=="approach" for f in r["effects"]):
                if not self._holds(r["conditions"],"actor",a) or not self._holds(r["conditions"],"target",b):
                    route={"status":"conditions no longer met","cells":[]}
                else:
                    path=self.navigation.route((a["x"],a["y"]),(b["x"],b["y"]),r["radius"])
                    route={"status":"arrived" if len(path)==1 else "reachable" if path else "blocked",
                           "cells":[list(p) for p in path]}
            mind["route"]=route
        return mind

    def recent_activities(self,limit=32):
        """Bounded, detached activity views from actual retained events."""
        number(limit,1,60,"activity limit")
        if not self.living_agents:return []
        result=[]
        for event in reversed(self.events):
            meta=self._activities.get(event["rule"])
            if meta is None:continue
            view=activity_view(event,self._rules_by_id[event["rule"]],meta["kind"],self._types)
            if view is not None:result.append(view)
            if len(result)==limit:break
        # Only track pairs represented in the bounded observation. Scan the
        # retained journal once; nothing is stored on entities or in saves.
        wanted={a["id"]:a for a in result}
        contacts={pair:{} for e in self.events if e["id"] in wanted
                  if (pair:=contact_pair(e)) is not None}
        if contacts:
            for event in self.events:
                pair=contact_pair(event)
                if pair not in contacts:continue
                counts=contacts[pair]
                if event["id"] in wanted:
                    view=wanted[event["id"]]
                    if view["kind"]=="conversation":
                        meta=self._activities[event["rule"]]
                        updated=activity_view(event,self._rules_by_id[event["rule"]],meta["kind"],self._types,counts)
                        view.update(updated)
                    else:view["contact"]=dict(counts)
                meta=self._activities.get(event["rule"])
                if meta and meta["kind"] in CONTACT_KINDS:
                    kind=meta["kind"];counts[kind]=counts.get(kind,0)+1
        return list(reversed(result))

    @classmethod
    def restore(cls,snapshot):
        if not isinstance(snapshot,dict) or snapshot.get("format") not in ("evercore-genesis-1","evercore-genesis-2","evercore-genesis-3","evercore-genesis-4","evercore-genesis-5"):raise ValueError("Unknown Genesis save format")
        hourly=snapshot["format"]!="evercore-genesis-1"
        agents=snapshot["format"] in ("evercore-genesis-3","evercore-genesis-4","evercore-genesis-5")
        minds=snapshot["format"] in ("evercore-genesis-4","evercore-genesis-5")
        shape(snapshot,"format spec seed day next_id next_event entities events"+(" hour" if hourly else "")+(" minds" if minds else ""),"snapshot")
        w=cls(snapshot["spec"],snapshot["seed"])
        if snapshot["format"]!=f"evercore-genesis-{w._spec['schema']}" or hourly!=w.hourly or agents!=w.living_agents or minds!=w.autonomous:raise ValueError("Clock/save format mismatch")
        w.day=number(snapshot["day"],0,MAX_DAY,"day")
        if hourly:w.hour=number(snapshot["hour"],0,0 if w.day==MAX_DAY else 23,"hour")
        w.next_id=number(snapshot["next_id"],1,2**63-1,"next entity")
        w.next_event=number(snapshot["next_event"],1,2**63-1,"next event")
        w.entities={}
        def entity(e):
            shape(e,"id type x y attrs last","entity"); n=number(e["id"],1,w.next_id-1,"id")
            if not isinstance(e["type"],str) or e["type"] not in w._types:raise ValueError("Unknown entity")
            number(e["x"],0,w._spec["width"]-1,"x");number(e["y"],0,w._spec["height"]-1,"y")
            if w.navigation and not w.navigation.passable((e["x"],e["y"])):raise ValueError("Entity occupies blocked terrain")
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
        known=set(); previous_time=0; rules={r["id"]:r["label"] for r in w._spec["rules"]}
        for i,e in enumerate(events):
            shape(e,"id day rule label actor target parents changes"+(" hour" if hourly else "")+(" participants" if agents else ""),"event")
            number(e["id"],w.next_event-len(events)+i,w.next_event-len(events)+i,"event id")
            if hourly:
                day=number(e["day"],0,w.day,"event day");hour=number(e["hour"],0,23,"event hour")
                previous_time=number(day*HOURS_PER_DAY+hour,max(1,previous_time),w.day*HOURS_PER_DAY+w.hour,"event time")
            else:previous_time=number(e["day"],max(1,previous_time),w.day,"event day")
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
            if agents:
                participants=e["participants"]
                meta=w._activities.get(e["rule"])
                if meta is None:
                    if participants is not None:raise ValueError("Unexpected activity participants")
                else:
                    shape(participants,"actor target","activity participants")
                    r=w._rules_by_id[e["rule"]]
                    before_changes={c["id"]:c["before"] for c in e["changes"]}
                    for side in ("actor","target"):
                        person=participants[side]
                        if not r[side]:
                            if person is not None or e[side]!=0:raise ValueError("Unexpected activity target")
                            continue
                        if (entity(person)!=e[side] or person["type"]!=r[side] or person["last"]>=e["id"]
                            or (person["id"] in before_changes and before_changes[person["id"]]!=person)):
                            raise ValueError("Mismatched activity participant")
                    a,b=participants["actor"],participants["target"]
                    if b and (a["id"]==b["id"] or abs(a["x"]-b["x"])+abs(a["y"]-b["y"])>r["radius"]):
                        raise ValueError("Activity participants out of range")
                    if not w._holds(r["conditions"],"actor",a) or b and not w._holds(r["conditions"],"target",b):
                        raise ValueError("Activity participant conditions not met")
                    if activity_view(e,r,meta["kind"],w._types) is None:
                        # Single-effect tagged events must record actual activity.
                        raise ValueError("Invalid activity evidence")
        if any(e["last"] and e["last"] not in known for e in w.entities.values()):raise ValueError("Invalid last event")
        if not events and w.next_event!=1:raise ValueError("Missing event history")
        if len(events)!=min(w.next_event-1,MAX_EVENTS):raise ValueError("Invalid retained history length")
        w.events=deepcopy(events)
        if minds:w._restore_minds(snapshot["minds"])
        return w

    def _restore_minds(self,records):
        expected={n for n,e in self.entities.items() if e["type"] in self._mind_types}
        current_stamp=self.day*24+self.hour
        history={e["id"]:e for e in self.events}
        restored={};last_id=0
        for m in array(records,0,self._spec["capacity"]):
            shape(m,"id traits shift goal memory relations","mind")
            n=number(m["id"],1,self.next_id-1,"mind id")
            if n<=last_id or n not in expected:raise ValueError("Invalid mind ownership")
            last_id=n
            generated=new_mind(self.seed,n)
            shape(m["traits"]," ".join(TRAITS),"personality")
            for key in TRAITS:number(m["traits"][key],0,100,"trait")
            number(m["shift"],0,5,"routine shift")
            if m["traits"]!=generated["traits"] or m["shift"]!=generated["shift"]:
                raise ValueError("Invalid deterministic personality")
            g=shape(m["goal"],"rule target status stamp","goal")
            number(g["stamp"],0,current_stamp,"goal time")
            target=number(g["target"],0,self.next_id-1,"goal target")
            if not isinstance(g["rule"],str) or g["status"] not in GOAL_STATUS:raise ValueError("Invalid goal")
            if g["rule"]:
                r=self._rules_by_id.get(g["rule"])
                if (r is None or not movement_choice(r) or r["actor"]!=self.entities[n]["type"]
                    or bool(r["target"])!=bool(target) or target==n or g["status"]=="idle"):
                    raise ValueError("Invalid movement goal")
            elif target or g["status"]!="idle":raise ValueError("Invalid idle goal")
            previous=0;previous_stamp=0
            for mem in array(m["memory"],0,MAX_MEMORY):
                shape(mem,"event rule kind other side stamp","memory")
                eid=number(mem["event"],previous+1,self.next_event-1,"memory event")
                stamp=number(mem["stamp"],max(1,previous_stamp),current_stamp,"memory time")
                previous=eid;previous_stamp=stamp
                other=number(mem["other"],0,self.next_id-1,"memory participant")
                if (not isinstance(mem["rule"],str) or mem["rule"] not in self._activities
                    or mem["kind"]!=self._activities[mem["rule"]]["kind"]
                    or mem["side"] not in ("actor","target") or other==n or (mem["side"]=="target" and not other)):
                    raise ValueError("Invalid memory")
                e=history.get(eid)
                opposite="target" if mem["side"]=="actor" else "actor"
                if e and (e["rule"]!=mem["rule"] or e[mem["side"]]!=n or e[opposite]!=other
                          or e["day"]*24+e["hour"]!=stamp):raise ValueError("Memory contradicts journal")
            previous=0
            for rel in array(m["relations"],0,MAX_RELATIONS):
                shape(rel,"id score count last","relationship")
                other=number(rel["id"],previous+1,self.next_id-1,"relationship id")
                previous=other
                if other==n:raise ValueError("Cannot relate to self")
                eid=number(rel["last"],1,self.next_event-1,"relationship event")
                count=number(rel["count"],1,min(MAX_CONTACTS,eid),"contact count")
                number(rel["score"],max(-100,-3*count),min(100,2*count),"affinity")
                e=history.get(eid)
                if e and (set((e["actor"],e["target"]))!={n,other}
                          or self._activities.get(e["rule"],{}).get("kind") not in AFFINITY):
                    raise ValueError("Relationship contradicts journal")
            restored[n]=deepcopy(m)
        if set(restored)!=expected:raise ValueError("Missing autonomous mind")
        self._minds=restored
