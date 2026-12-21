"""Validated data-driven scenario incidents; all effects are bounded built-in operations."""
from dataclasses import dataclass
import re
from .rules import integer,label

TRIGGERS=("scheduled","low_food","low_health","low_treasury")
STATS=("health","energy","skill","reputation")
APPROACHES=("skill","courage","social")
MAX_CHALLENGES=8
SECTORS=("agriculture","mining","manufacturing","fishing","technology","commerce","services","mixed")

@dataclass(frozen=True,slots=True)
class Challenge:
    key: str
    title: str
    trigger: str = "scheduled"
    interval: int = 14
    difficulty: int = 85
    reward: int = 20
    approach: str = "skill"
    impact_stat: str = "energy"
    impact: int = 8
    benefit_stat: str = "energy"
    benefit: int = 12
    sector: str = "any"
    def __post_init__(self):
        if not isinstance(self.key,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,23}",self.key):
            raise ValueError("Challenge key must be a short ASCII identifier")
        label(self.title,"challenge title")
        if self.trigger not in TRIGGERS or self.approach not in APPROACHES or self.impact_stat not in STATS or self.benefit_stat not in STATS:
            raise ValueError("Invalid challenge trigger or effect")
        if self.sector not in ("any",*SECTORS): raise ValueError("Invalid challenge sector")
        integer(self.interval,3,365,"challenge interval")
        integer(self.difficulty,20,180,"challenge difficulty")
        integer(self.reward,1,500,"challenge reward")
        integer(self.impact,0,30,"challenge impact")
        integer(self.benefit,1,30,"challenge benefit")
    @property
    def kind(self):
        return "activity_"+self.key
    @property
    def origin(self):
        return "incident_"+self.key

def definitions(scenario):
    return {c.kind:c for c in scenario.challenges}

def _change(a,stat,delta):
    lo=1 if stat=="health" else 0
    old=getattr(a,stat)
    new=max(lo,min(100,old+delta))
    setattr(a,stat,new)
    return new-old

def scheduled(w,t,people):
    """One active request per challenge/town; trigger checks use actual daily state."""
    if not people:return
    eligible=[a for a in people if a.alive and a.age>=16]
    if not eligible:return
    for index,c in enumerate(w.scenario.challenges):
        if c.sector!="any" and w.scenario.towns[t.id-1].sector!=c.sector: continue
        if (t.id,c.kind) in w._active or (w.day+t.id*3+index*5+w.seed)%c.interval or t.treasury<w.scenario.rules.quests.minimum_treasury:
            continue
        if c.trigger=="low_food" and t.food>=len(people)*w.scenario.rules.quests.shortage_days: continue
        if c.trigger=="low_health" and min(a.health for a in eligible)>=65:continue
        if c.trigger=="low_treasury" and t.treasury>=200:continue
        target=min(eligible,key=lambda a:(a.health,a.id)) if c.trigger=="low_health" else eligible[w._rng.randrange(len(eligible))]
        # Incident changes real stats; its affected resident is recorded as an actor.
        delta=_change(target,c.impact_stat,-c.impact)
        parent=t.shortage_event if c.trigger=="low_food" else 0
        trigger_note={"scheduled":"Scheduled incident","low_food":f"Food reserve {t.food} below threshold", "low_health":"Resident health below 65", "low_treasury":f"Treasury {t.treasury} below 200"}[c.trigger]
        cause=w._emit(c.origin,t.id,(target.id,),(parent,),f"{c.title} in {t.name}: {trigger_note}; {target.name}'s {c.impact_stat} changed by {delta}.")
        w._issue(c.kind,t,cause)

def resolve(w,q,c,a):
    target=w.agents[w.events[q.cause-1].actors[0]]
    score={"skill":a.skill+a.energy//2,"courage":a.courage+a.skill//2,"social":a.reputation+a.skill//2}[c.approach]+w._rng.randrange(60)
    if score>=c.difficulty and target.alive:
        delta=_change(target,c.benefit_stat,c.benefit)
        event=w._emit("activity_resolved",q.town,tuple(dict.fromkeys((a.id,target.id))),(q.accepted,q.cause),f"{c.title}: {a.name} helped {target.name}; {c.benefit_stat} changed by {delta}.",q.id)
        w._close(q,"completed",f"{a.name} earned {q.reward} gold for {c.title}.",(event,))
    else:
        delta=_change(a,"energy",-10)
        event=w._emit("activity_setback",q.town,(a.id,),(q.accepted,q.cause),f"{c.title}: {a.name} could not resolve the incident; energy changed by {delta}.",q.id)
        w._close(q,"failed",f"{c.title} remains unresolved.",(event,))
