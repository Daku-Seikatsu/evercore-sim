"""Optional deterministic motives, families, careers and town councils.

No language model, private information or wall clock enters the daily simulation.
Derived personality/goal data is not duplicated in snapshots.
"""
from collections import Counter
from dataclasses import dataclass, asdict, fields
from .scenario import integer

AMBITIONS=("service","adventure","prosperity","mastery","security")
POLICIES=("relief","security","development")
SOCIAL_KINDS={"household_formed","council_elected","council_policy","council_grant","career_changed","skill_developed","friendship_formed","friendship_deepened"}

@dataclass(slots=True)
class Household:
    a:int
    b:int
    town:int
    event:int

@dataclass(slots=True)
class Council:
    town:int
    leader:int
    policy:str
    election:int
    policy_event:int
    votes:int
    electorate:int

class Society:
    def __init__(self,seed):
        self.seed=seed
        self.households={}
        self.by_member={}
        self.councils={}

    def ambition(self,a):
        # Stateless fixed integer mixing; independent of core PRNG and iteration order.
        x=(self.seed ^ (a.id*0x9E3779B97F4A7C15)) & ((1<<64)-1)
        x^=x>>30;x=(x*0xBF58476D1CE4E5B9)&((1<<64)-1);x^=x>>27
        return AMBITIONS[x%len(AMBITIONS)]

    def goal(self,w,a):
        if not a.alive:return "deceased"
        if a.age<16:return "grow"
        if a.health<45:return "recover_health"
        if a.energy<35:return "rest"
        t=w.towns[a.town]
        if t.shortage_event and a.role=="farmer":return "feed_community"
        if t.threat and a.role=="guard":return "protect_community"
        return {"service":"help_others","adventure":"seek_adventure","prosperity":"earn_gold","mastery":"develop_skill","security":"build_stability"}[self.ambition(a)]

    def rest_threshold(self,w,a,base):
        return min(90,base+(12 if a.health<45 else 6 if self.ambition(a)=="security" else 0))

    def quest_bonus(self,w,a,q):
        ambition=self.ambition(a)
        if ambition=="service" and q.kind=="relief":return 32
        if ambition=="adventure" and q.kind=="patrol":return 32
        if ambition=="prosperity":return min(30,q.reward//2)
        if ambition=="security" and q.kind=="patrol":return -20
        return 0

    def family_parents(self,tid,adults):
        available={a.id for a in adults}
        return [(h.a,h.b) for _,h in sorted(self.households.items()) if h.town==tid and h.a in available and h.b in available]

    def household_tick(self,w,tid,people):
        # Existing partners maintain affinity while both are present.
        present={a.id for a in people}
        for a in people:
            h=self.households.get(a.id)
            if h and h.b in present and h.b in a.relations:
                b=w.agents[h.b];a.relations[b.id]=b.relations[a.id]=min(100,a.relations[b.id]+3)
        candidates=[a for a in people if 20<=a.age<=60 and a.id not in self.by_member and len(a.relations)<12]
        if len(candidates)<2:return
        # Match one pair per town per weekly round, using bounded existing affinity.
        a=min(candidates,key=lambda x:(-sum(x.relations.values()),x.id))
        def eligible(b):
            return (b.id in a.relations or (len(a.relations)<12 and len(b.relations)<12)) and b.id!=a.id and b.id not in a.parents and a.id not in b.parents and not (set(a.parents)&set(b.parents))
        others=[b for b in candidates if eligible(b)]
        if not others:return
        b=max(others,key=lambda x:(a.relations.get(x.id,0),-abs(a.age-x.age),-x.id))
        # A partnership is a co-resident adult household, not simulated intimacy.
        a,b=sorted((a,b),key=lambda x:x.id)
        e=w._emit("household_formed",tid,(a.id,b.id),tuple(a.memory[-1:]+b.memory[-1:]),
                  f"{a.name} and {b.name} established a shared household in {w.towns[tid].name}.")
        affinity=max(20,a.relations.get(b.id,0));a.relations[b.id]=b.relations[a.id]=affinity
        h=Household(a.id,b.id,tid,e)
        self.households[a.id]=h;self.by_member[a.id]=self.by_member[b.id]=a.id

    @staticmethod
    def policy(t):
        return "relief" if t.shortage_event else "security" if t.threat else "development"

    def elect(self,w,tid,people):
        adults=[a for a in people if a.age>=18]
        if not adults:return
        candidates=sorted(adults,key=lambda a:(-(a.reputation+a.skill),a.id))[:3]
        votes=Counter()
        for voter in adults:
            choice=max(candidates,key=lambda a:(voter.relations.get(a.id,0)*2+a.reputation+a.skill//2,-a.id))
            votes[choice.id]+=1
        winner=max(candidates,key=lambda a:(votes[a.id],-a.id))
        old=self.councils.get(tid)
        policy=self.policy(w.towns[tid])
        e=w._emit("council_elected",tid,(winner.id,),(old.election if old else 0,),
                  f"{winner.name} was elected steward of {w.towns[tid].name} with {votes[winner.id]} of {len(adults)} votes.")
        self.councils[tid]=Council(tid,winner.id,policy,e,e,votes[winner.id],len(adults))

    def govern(self,w,tid,people):
        c=self.councils.get(tid)
        if not c or not w.agents[c.leader].alive:return
        t=w.towns[tid];policy=self.policy(t)
        if policy!=c.policy:
            e=w._emit("council_policy",tid,(c.leader,),(c.policy_event,t.shortage_event,t.threat_event if t.threat else 0),
                      f"{t.name}'s council adopted a {policy} policy.")
            c.policy=policy;c.policy_event=e
        if t.treasury<100:return
        # Allocate finite treasury to actual needs or relevant workers.
        if policy=="relief":
            targets=[a for a in people if a.age>=16 and a.health<75 and a.gold<40]
            key=lambda a:(a.health,a.gold,a.id)
        elif policy=="security":
            targets=[a for a in people if a.role=="guard" and a.age>=16 and a.gold<100]
            key=lambda a:(a.gold,a.id)
        else:
            targets=[a for a in people if a.role in ("artisan","farmer") and a.age>=16 and a.gold<100]
            key=lambda a:(a.gold,a.id)
        if not targets:return
        target=min(targets,key=key);amount=min(12,t.treasury-80,10**12-target.gold)
        if amount<=0:return
        t.treasury-=amount;target.gold+=amount
        w._emit("council_grant",tid,(target.id,),(c.policy_event,t.shortage_event if policy=="relief" else 0),
                f"{t.name}'s {policy} council awarded {target.name} {amount} gold from the treasury.")

    def careers(self,w,tid,people,busy):
        t=w.towns[tid]
        adults=[a for a in people if a.age>=16];free=[a for a in adults if a.id not in busy]
        if not free:return
        count=Counter(a.role for a in adults)
        # Demand-driven retraining; one transition per town every 28 days.
        destination=None;cause=0
        if t.shortage_event and count["farmer"]*2<len(adults):destination="farmer";cause=t.shortage_event
        elif t.threat and count["guard"]*5<len(adults):destination="guard";cause=t.threat_event
        elif not t.shortage_event and not t.threat and count["farmer"]*2>len(adults) and count["artisan"]*5<len(adults):destination="artisan"
        if destination:
            candidates=[a for a in free if a.role!=destination and (a.role!="farmer" or count["farmer"]*2>len(adults))]
            if candidates:
                affinity={"farmer":"service","guard":"security","artisan":"mastery"}[destination]
                a=max(candidates,key=lambda x:(self.ambition(x)==affinity,x.skill,-x.id))
                old=a.role;a.role=destination
                c=self.councils.get(tid)
                w._emit("career_changed",tid,(a.id,),(cause,c.policy_event if c else 0),f"{a.name} retrained from {old} to {destination} in response to local demand.")
        # A small mastery reward for actual employed residents.
        workers=[a for a in free if a.action.startswith("work:") and a.skill<100]
        if workers:
            a=max(workers,key=lambda x:(self.ambition(x)=="mastery",x.skill,-x.id))
            a.skill+=1
            w._emit("skill_developed",tid,(a.id,),tuple(a.memory[-1:]),f"{a.name} improved practical skills through work (skill {a.skill}).")

    def tick(self,w):
        weekly=w.day%7==1;monthly=w.day%28==1;season=w.day%90==1
        if not (weekly or season):return
        pop=w._residents()
        busy={w.quests[q].agent for q in w._active.values() if w.quests[q].agent}
        if w.geo:busy|=w.geo.busy()
        if w.adventure:busy|=w.adventure.busy()
        for tid,people in pop.items():
            if season or tid not in self.councils or not w.agents[self.councils[tid].leader].alive:self.elect(w,tid,people)
            if weekly:
                self.household_tick(w,tid,[a for a in people if a.id not in busy])
                self.govern(w,tid,people)
            if monthly:self.careers(w,tid,people,busy)

    def snapshot(self):
        return {"households":[asdict(h) for _,h in sorted(self.households.items())],
                "councils":[asdict(c) for _,c in sorted(self.councils.items())]}

    def view(self,w):
        pop=w._residents()
        counts=Counter(h.town for h in self.households.values() if w.agents[h.a].alive or w.agents[h.b].alive)
        return {"settlements":[{"town":tid,"households":counts[tid],"goals":dict(Counter(self.goal(w,a) for a in people)),
                                "council":asdict(self.councils[tid]) if tid in self.councils else None,
                                "leader_name":w.agents[self.councils[tid].leader].name if tid in self.councils else None}
                               for tid,people in pop.items()],
                "events":[asdict(e) for e in reversed(w.events[-250:]) if e.kind in SOCIAL_KINDS][:30]}

    def agent(self,w,a):
        hid=self.by_member.get(a.id)
        h=self.households.get(hid)
        partner=(h.b if h.a==a.id else h.a) if h else None
        children=[x.id for x in w.agents.values() if a.id in x.parents]
        parent_hid=next((self.by_member[p] for p in a.parents if p in self.by_member),None)
        return {"ambition":self.ambition(a),"goal":self.goal(w,a),"household":hid or parent_hid,
                "partner":partner,"children":children[:100],"child_count":len(children),"parents":list(a.parents)}

def restore_society(w,raw):
    s=Society(w.seed)
    if not isinstance(raw,dict) or set(raw)!={"households","councils"}:raise ValueError("Invalid society state")
    def records(items,cls,limit):
        if not isinstance(items,list) or len(items)>limit:raise ValueError("Invalid society records")
        for item in items:
            if not isinstance(item,dict) or set(item)!={f.name for f in fields(cls)}:raise ValueError("Invalid society fields")
            yield cls(**item)
    for h in records(raw["households"],Household,len(w.agents)//2):
        integer(h.a,1,len(w.agents),"household member");integer(h.b,h.a+1,len(w.agents),"household member")
        integer(h.town,1,len(w.towns),"town");integer(h.event,1,len(w.events),"household event")
        e=w.events[h.event-1]
        if h.a in s.by_member or h.b in s.by_member or e.kind!="household_formed" or e.actors!=(h.a,h.b) or e.town!=h.town or any(w.agents[a].town!=h.town for a in (h.a,h.b)):raise ValueError("Invalid household")
        if h.a in w.agents[h.b].parents or h.b in w.agents[h.a].parents or set(w.agents[h.a].parents)&set(w.agents[h.b].parents):raise ValueError("Invalid family relationship")
        s.households[h.a]=h;s.by_member[h.a]=s.by_member[h.b]=h.a
    for a in w.agents.values():
        if a.parents:
            if len(a.parents)!=2 or s.by_member.get(a.parents[0]) is None or s.by_member.get(a.parents[0])!=s.by_member.get(a.parents[1]):raise ValueError("Invalid household parentage")
    for c in records(raw["councils"],Council,len(w.towns)):
        integer(c.town,1,len(w.towns),"council town");integer(c.leader,1,len(w.agents),"leader")
        integer(c.election,1,len(w.events),"election");integer(c.policy_event,c.election,len(w.events),"policy event")
        integer(c.electorate,1,len(w.agents),"electorate");integer(c.votes,1,c.electorate,"votes")
        e=w.events[c.election-1];p=w.events[c.policy_event-1]
        if c.town in s.councils or c.policy not in POLICIES or w.agents[c.leader].town!=c.town or e.kind!="council_elected" or e.town!=c.town or e.actors!=(c.leader,) or p.town!=c.town or p.actors!=(c.leader,) or p.kind!=("council_elected" if c.policy_event==c.election else "council_policy"):raise ValueError("Invalid council")
        s.councils[c.town]=c
    return s
