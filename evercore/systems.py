"""Bounded declarative world systems: stocks, recipes, faction levies, objectives."""
from dataclasses import dataclass,asdict
import re
from .rules import integer,label

BASE_ROLES=("farmer","merchant","guard","adventurer","artisan")
def key(s):
    if not isinstance(s,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,23}",s):raise ValueError("Invalid system identifier")
    return s

@dataclass(frozen=True,slots=True)
class Resource:
    key:str
    title:str
    initial:int=50
    capacity:int=10000
    def __post_init__(self):
        key(self.key);label(self.title,"resource")
        integer(self.capacity,1,1000000,"capacity");integer(self.initial,0,self.capacity,"initial stock")

@dataclass(frozen=True,slots=True)
class Job:
    key:str
    title:str
    role:str
    output:str
    rate:int=1
    input:str=""
    cost:int=0
    def __post_init__(self):
        key(self.key);label(self.title,"job");key(self.output)
        if self.role not in BASE_ROLES:raise ValueError("Unknown base role")
        integer(self.rate,1,20,"rate");integer(self.cost,0,20,"cost")
        if self.input:
            key(self.input)
            if self.input==self.output or not self.cost:raise ValueError("Invalid conversion")
        elif self.cost:raise ValueError("Cost without input")

@dataclass(frozen=True,slots=True)
class Faction:
    key:str
    title:str
    seat:int
    members:tuple[int,...]
    levy_resource:str=""
    levy:int=0
    interval:int=7
    reserve:int=0
    aid:int=0
    def __post_init__(self):
        key(self.key);label(self.title,"faction")
        integer(self.seat,1,32,"seat")
        if not isinstance(self.members,tuple) or not 1<=len(self.members)<=32:raise ValueError("Invalid members")
        for i in self.members:integer(i,1,32,"member")
        if len(set(self.members))!=len(self.members) or self.seat not in self.members:raise ValueError("Invalid membership")
        integer(self.levy,0,500,"levy");integer(self.interval,1,365,"interval")
        if self.levy_resource:key(self.levy_resource)
        if bool(self.levy)!=bool(self.levy_resource):raise ValueError("Levy needs resource and amount")
        integer(self.reserve,0,1000000,"reserve");integer(self.aid,0,500,"aid")
        if (self.reserve or self.aid) and not self.levy_resource:raise ValueError("Reserve rules need a levy resource")
        if self.aid and not self.reserve:raise ValueError("Aid requires a reserve target")

@dataclass(frozen=True,slots=True)
class Objective:
    key:str
    title:str
    resource:str
    threshold:int
    town:int=0
    comparison:str="at_least"
    metric:str="resource"
    outcome:str="milestone"
    def __post_init__(self):
        key(self.key);label(self.title,"objective")
        if self.metric not in ("resource","population","treasury","day"):raise ValueError("Unknown objective metric")
        if self.outcome not in ("milestone","victory","defeat"):raise ValueError("Unknown objective outcome")
        if self.metric=="resource":key(self.resource)
        elif self.resource!="":raise ValueError("Non-resource objective requires empty resource")
        if self.metric=="day" and self.town!=0:raise ValueError("Day objective is global only")
        if self.comparison not in ("at_least","at_most"):raise ValueError("Unknown objective comparison")
        integer(self.threshold,0 if self.comparison=="at_most" else 1,32000000,"threshold");integer(self.town,-1,32,"town")

@dataclass(frozen=True,slots=True)
class Systems:
    resources:tuple[Resource,...]
    jobs:tuple[Job,...]=()
    factions:tuple[Faction,...]=()
    objectives:tuple[Objective,...]=()
    politics:bool=False
    specialties:bool=False
    stop_on_outcome:bool=False
    def __post_init__(self):
        for records,cls,limit in ((self.resources,Resource,12),(self.jobs,Job,12),(self.factions,Faction,8),(self.objectives,Objective,8)):
            if not isinstance(records,tuple) or len(records)>limit or any(type(r) is not cls for r in records) or len({r.key for r in records})!=len(records):raise ValueError("Invalid system records")
        if any(type(v) is not bool for v in (self.politics,self.specialties,self.stop_on_outcome)):raise ValueError("Invalid system flags")
        if self.politics and not self.factions:raise ValueError("Politics needs factions")
        if not self.resources:raise ValueError("At least one custom resource")
        keys={r.key for r in self.resources}
        if any(j.output not in keys or (j.input and j.input not in keys) for j in self.jobs) or any(f.levy_resource and f.levy_resource not in keys for f in self.factions) or any(o.metric=="resource" and o.resource not in keys for o in self.objectives):raise ValueError("Unknown resource reference")
        caps={r.key:r.capacity for r in self.resources}
        if any(f.reserve>caps[f.levy_resource] for f in self.factions if f.levy_resource):raise ValueError("Reserve exceeds resource capacity")
        members=[i for f in self.factions for i in f.members]
        if len(members)!=len(set(members)):raise ValueError("Duplicate faction membership")
    def to_dict(self):
        data=asdict(self)
        # Default fields must not alter v0.9 canonical checkpoints or journal digests.
        for objective in data["objectives"]:
            if objective["comparison"]=="at_least":objective.pop("comparison")
            if objective["metric"]=="resource":objective.pop("metric")
            if objective["outcome"]=="milestone":objective.pop("outcome")
        for faction in data["factions"]:
            if not faction["reserve"]:faction.pop("reserve")
            if not faction["aid"]:faction.pop("aid")
        for flag in ("politics","specialties","stop_on_outcome"):
            if not data[flag]:data.pop(flag)
        return data
    def validate_towns(self,count):
        if any(i>count for f in self.factions for i in f.members) or any(o.town>count for o in self.objectives):raise ValueError("Unknown systems settlement")
    @classmethod
    def from_dict(cls,raw):
        if not isinstance(raw,dict) or set(raw)-{"resources","jobs","factions","objectives","politics","specialties","stop_on_outcome"} or "resources" not in raw:raise ValueError("Invalid systems definition")
        result={}
        for name,typ,lim in (("resources",Resource,12),("jobs",Job,12),("factions",Faction,8),("objectives",Objective,8)):
            vals=raw.get(name,[])
            if not isinstance(vals,(tuple,list)) or len(vals)>lim or any(not isinstance(v,dict) for v in vals):raise ValueError("Invalid system list")
            if name=="factions" and any(not isinstance(v.get("members"),(tuple,list)) or len(v["members"])>32 for v in vals):raise ValueError("Invalid faction members")
            try:
                result[name]=tuple(typ(**({**v,"members":tuple(v["members"])} if name=="factions" else v)) for v in vals)
            except (TypeError,KeyError) as exc:raise ValueError("Invalid system fields") from exc
        return cls(**result,**{k:raw[k] for k in ("politics","specialties","stop_on_outcome") if k in raw})

class SystemState:
    def __init__(self,spec,ntowns):
        self.stock={i:{r.key:r.initial for r in spec.resources} for i in range(1,ntowns+1)}
        self.completed={}
        from .politics import Politics
        self.politics=Politics(spec,ntowns) if spec.politics else None
        self.groups={role:tuple(j for j in spec.jobs if j.role==role) for role in BASE_ROLES}
    def snapshot(self):
        return {"stock":{str(i):dict(v) for i,v in self.stock.items()},"completed":dict(self.completed),**({"politics":self.politics.snapshot()} if self.politics else {})}
    def view(self,w):
        result={"enabled":True,"definition":w.scenario.systems.to_dict(),**self.snapshot()}
        result["outcome"]=self.outcome(w)
        return result
    def outcome(self,w):
        terminal=[(self.completed[o.key],o.key,o.outcome) for o in w.scenario.systems.objectives if o.outcome!="milestone" and o.key in self.completed]
        if terminal:
            event,objective,outcome=min(terminal)
            return {"status":outcome,"objective":objective,"event":event}
        return {"status":"ongoing"}
    def stopped(self,w):return w.scenario.systems.stop_on_outcome and self.outcome(w)["status"]!="ongoing"
    def specialty(self,a):
        jobs=self.groups[a.role]
        return jobs[(a.id-1)%len(jobs)].key if a.age>=16 and a.alive and jobs else None
    def transfer(self,w,source,target,resource,amount,kind="system_transfer",causes=()):
        integer(source,1,len(w.towns),"source");integer(target,1,len(w.towns),"target");integer(amount,1,1000000,"amount")
        caps={r.key:r.capacity for r in w.scenario.systems.resources}
        if source==target or not isinstance(resource,str) or resource not in caps or self.stock[source][resource]<amount or self.stock[target][resource]+amount>caps[resource]:raise ValueError("Invalid resource transfer")
        from .engine import MAX_EVENTS
        if len(w.events)>=MAX_EVENTS:raise ValueError("Event history full")
        self.stock[source][resource]-=amount;self.stock[target][resource]+=amount
        return w._emit(kind,target,causes=causes,summary=f"{amount} {resource} moved from {w.towns[source].name} to {w.towns[target].name}.")
    def tick(self,w,pop,busy):
        spec=w.scenario.systems
        caps={r.key:r.capacity for r in spec.resources}
        groups=self.groups
        for tid,people in pop.items():
            counts={r:0 for r in BASE_ROLES}
            for a in people:
                if a.alive and a.age>=16 and a.id not in busy and a.action.startswith("work:"):counts[a.role]+=1
            stock=self.stock[tid]
            # Allocate each worker to at most one authored recipe. Rotate the
            # remainder by day for fairness; execute recipes in authored order.
            allocation={}
            for role,jobs in groups.items():
                if not jobs:continue
                n=len(jobs);base,extra=divmod(counts[role],n)
                for index,j in enumerate(jobs):
                    allocation[j.key]=base+int((index-w.day)%n<extra)
            if spec.specialties:
                allocation={j.key:0 for j in spec.jobs}
                for a in people:
                    if a.id not in busy and a.action.startswith("work:"):
                        job=self.specialty(a)
                        if job:allocation[job]+=1
            for j in spec.jobs:
                units=min(allocation[j.key],(caps[j.output]-stock[j.output])//j.rate)
                if j.input:units=min(units,stock[j.input]//j.cost);stock[j.input]-=units*j.cost
                stock[j.output]+=units*j.rate
        for f in spec.factions:
            if f.levy and w.day%f.interval==0:
                members=self.politics.members(f.key) if self.politics else f.members
                for source in members:
                    if source==f.seat:continue
                    r=f.levy_resource
                    n=min(f.levy,max(0,self.stock[source][r]-f.reserve),caps[r]-self.stock[f.seat][r])
                    if n:self.transfer(w,source,f.seat,r,n,"system_levy")
                if f.aid:
                    for target in members:
                        if target==f.seat:continue
                        n=min(f.aid,max(0,f.reserve-self.stock[target][r]),max(0,self.stock[f.seat][r]-f.reserve))
                        if n:self.transfer(w,f.seat,target,r,n,"system_aid")
        if self.politics:self.politics.tick(w,self)
        for o in spec.objectives:
            if o.key in self.completed:continue
            if o.metric=="day":amount=w.day
            else:
                if o.metric=="resource":values={tid:stock[o.resource] for tid,stock in self.stock.items()}
                elif o.metric=="population":values={tid:sum(a.alive for a in people) for tid,people in pop.items()}
                else:values={tid:t.treasury for tid,t in w.towns.items()}
                if o.town==-1:amount=min(values.values()) if o.comparison=="at_least" else max(values.values())
                elif o.town==0:amount=sum(values.values())
                else:amount=values[o.town]
            achieved=amount>=o.threshold if o.comparison=="at_least" else amount<=o.threshold
            if achieved:
                scope="; every settlement meets the bound" if o.town==-1 else ""
                unit=o.resource if o.metric=="resource" else o.metric
                self.completed[o.key]=w._emit("system_objective",max(1,o.town),summary=f"{o.key}: {o.title} achieved ({amount} {unit}{scope}).")
    @classmethod
    def restore(cls,w,raw):
        if not isinstance(raw,dict) or set(raw)!=({"stock","completed","politics"} if w.scenario.systems.politics else {"stock","completed"}) or not isinstance(raw["stock"],dict) or not isinstance(raw["completed"],dict):raise ValueError("Invalid system state")
        state=cls(w.scenario.systems,len(w.towns));caps={r.key:r.capacity for r in w.scenario.systems.resources}
        if set(raw["stock"])!={str(t) for t in w.towns}:raise ValueError("Invalid stock towns")
        for t,stock in raw["stock"].items():
            if not isinstance(stock,dict) or set(stock)!=set(caps):raise ValueError("Invalid stock resources")
            state.stock[int(t)]={k:integer(v,0,caps[k],"stock") for k,v in stock.items()}
        objectives={o.key:o for o in w.scenario.systems.objectives}
        for k,eid in raw["completed"].items():
            if k not in objectives:raise ValueError("Unknown objective")
            integer(eid,1,len(w.events),"objective event")
            e=w.events[eid-1]
            if e.kind!="system_objective" or e.town!=max(1,objectives[k].town) or not e.summary.startswith(k+": "):raise ValueError("Invalid objective linkage")
            state.completed[k]=eid
        if state.politics:
            from .politics import Politics
            state.politics=Politics.restore(w,raw["politics"])
        return state

def offline_systems(prompt,scenario):
    from .profiles import select
    profile,_=select(prompt)
    names={"dystopian":("materials","manufactured_goods"),"space":("ore","components"),"outbreak":("supplies","medical_kits"),"campus":("study_materials","projects"),"competition":("training_supplies","equipment"),"urban":("materials","infrastructure_parts")}
    resource,product=names.get(profile,("materials","goods"))
    r=(Resource(resource,resource.replace("_"," ").title()),Resource(product,product.replace("_"," ").title(),0))
    jobs=(Job("collector","Supply worker","farmer",resource,2),Job("maker","Specialist","artisan",product,1,resource,2))
    factions=(Faction("directorate","Central administration",1,tuple(range(1,len(scenario.towns)+1)),product,5,7),) if profile=="dystopian" else ()
    return Systems(r,jobs,factions,(Objective("production_goal","Build a shared stockpile",product,100),))
