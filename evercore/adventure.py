"""Opt-in single avatar: deterministic commands over the shared causal world."""
from .rules import integer

ITEMS = {"ration": 2, "blade": 35, "armor": 30, "relic": 0, "salvage": 0}
FIELDS = {"join": {"actor"}, "travel": {"town"}, "explore": set(), "fight": set(),
          "buy": {"item"}, "equip": {"item"}, "use": {"item"}, "rest": set(), "claim": {"quest"}}


class Adventure:
    def __init__(self):
        self.actor = self.location = self.event = self.quest = 0
        self.last_day = -1
        self.journey = None
        self.inventory = dict.fromkeys(ITEMS, 0)
        self.equipped = dict.fromkeys(("blade", "armor"), False)
        self.visited = []

    def snapshot(self):
        return dict(actor=self.actor, location=self.location, event=self.event, quest=self.quest,
                    last_day=self.last_day, journey=dict(self.journey) if self.journey else None,
                    inventory=dict(self.inventory), equipped=dict(self.equipped), visited=list(self.visited))

    def reserved(self):
        return {self.actor} if self.actor else set()

    def busy(self):
        return self.reserved() if self.journey else set()

    def emit(self, w, kind, summary, causes=()):
        self.event = w._emit(kind, self.location, (self.actor,), (self.event, *causes), summary)

    def path(self, w):
        j = self.journey
        return w.geo.route(j["origin"], j["target"]) if j["kind"] == "travel" else w.geo.path(w.geo.towns[j["origin"]], w.geo.sites[j["origin"]])

    def marker(self, w):
        if self.journey:
            path = self.path(w)
            elapsed = w.day-self.journey["start"]
            if self.journey["kind"] == "explore":
                elapsed = min(elapsed, 2*w.geo.duration(path)-elapsed)
            return (*w.geo.position(path, elapsed), "player_"+self.journey["kind"])
        if self.quest:
            q = w.quests[self.quest]
            return (*w.geo.position(w.geo.quest_path(w,q), w.day-w.events[q.accepted-1].day), "player_quest")
        return (*w.geo.towns[self.location], "player")

    def tick(self, w):
        if not self.actor or not self.journey:
            return
        a = w.agents[self.actor]
        if not a.alive:
            self.journey = None
            self.emit(w,"player_journey_ended",f"{a.name}'s journey ended.")
            return
        j = self.journey
        duration = w.geo.duration(self.path(w))
        elapsed = w.day-j["start"]
        if j["kind"] == "travel" and elapsed >= duration:
            self.location = j["target"]
            self.journey = None
            self.emit(w,"player_arrived",f"{a.name} arrived in {w.towns[self.location].name}.")
        elif j["kind"] == "explore":
            if elapsed >= duration and self.location not in self.visited:
                if self.location not in w.geo.discovered:
                    w.geo.discovered[self.location] = w._emit("site_discovered",self.location,(a.id,),(j["event"],),f"{a.name} charted a landmark.")
                self.visited.append(self.location)
                self.inventory["relic"] = min(99,self.inventory["relic"]+1)
                self.emit(w,"player_explored",f"{a.name} recovered a relic at the landmark.",(w.geo.discovered[self.location],))
            if elapsed >= 2*duration:
                self.journey = None
                self.emit(w,"player_arrived",f"{a.name} returned from the landmark.")

    def quest_closed(self, w, q):
        if self.quest == q.id:
            if q.status == "completed" or w.geo.quest_ready(w,q):
                self.location = q.town
            self.quest = 0
            self.event = q.outcome

    def action(self, w, command):
        from .engine import MAX_EVENTS
        if not isinstance(command,dict) or not isinstance(command.get("action"),str):
            raise ValueError("Invalid adventure command")
        op = command["action"]
        if op not in FIELDS or set(command) != {"action"}|FIELDS[op]:
            raise ValueError("Unknown adventure action or fields")
        if len(w.events)>=MAX_EVENTS-2:
            raise ValueError("Event history full")
        if op == "join":
            aid = integer(command["actor"],1,len(w.agents),"actor")
            a = w.agents[aid]
            if self.actor or not a.alive or a.age<16 or aid in w.geo.busy() or any(q.agent==aid and q.status=="accepted" for q in w.quests.values()):
                raise ValueError("Actor unavailable")
            self.actor, self.location = aid, a.town
            self.emit(w,"player_joined",f"{a.name} became a player-controlled resident.")
            return self.view(w)
        if not self.actor or not w.agents[self.actor].alive or self.journey or self.quest or self.last_day==w.day:
            raise ValueError("Actor unavailable; advance time or finish current activity")
        a = w.agents[self.actor]
        t = w.towns[self.location]
        if op in ("travel","explore"):
            target = integer(command["town"],1,len(w.towns),"town") if op=="travel" else self.location
            if (op=="travel" and target==self.location) or (op=="explore" and target in self.visited) or a.energy<15:
                raise ValueError("Destination unavailable or insufficient energy")
            self.emit(w,"player_departed" if op=="travel" else "exploration_started",f"{a.name} departed for "+(w.towns[target].name if op=="travel" else "a nearby landmark")+".")
            self.journey = dict(kind=op,origin=self.location,target=target,start=w.day,event=self.event)
            a.energy -= 15
        elif op in ("buy","equip","use"):
            item = command["item"]
            if not isinstance(item,str) or item not in ITEMS:
                raise ValueError("Unknown item")
            if op=="buy":
                price = ITEMS[item]
                if not price or a.gold<price or t.treasury+price>10**12 or self.inventory[item]>=(99 if item=="ration" else 1) or (item=="ration" and t.food<1):
                    raise ValueError("Cannot purchase item")
                a.gold -= price
                t.treasury += price
                if item=="ration": t.food -= 1
                self.inventory[item] += 1
            elif op=="equip":
                if item not in self.equipped or not self.inventory[item]:
                    raise ValueError("Equipment not owned")
                self.equipped[item] = not self.equipped[item]
            else:
                if item!="ration" or not self.inventory[item]:
                    raise ValueError("No usable item")
                self.inventory[item] -= 1
                a.health = min(100,a.health+15)
            self.emit(w,"player_"+op,f"{a.name} performed {op} with {item}.")
        elif op=="rest":
            a.energy = min(100,a.energy+25)
            self.emit(w,"player_rested",f"{a.name} rested.")
        elif op=="fight":
            if not t.threat or a.energy<20:
                raise ValueError("No encounter or insufficient energy")
            a.energy-=20
            success = a.skill+a.courage+25*self.equipped["blade"]+w._rng.randrange(60)>=t.threat+w.scenario.rules.quests.patrol_difficulty
            if success:
                t.threat=0
                a.reputation=min(100,a.reputation+5)
                self.inventory["salvage"]=min(99,self.inventory["salvage"]+1)
            else:
                a.health=max(1,a.health-(8 if self.equipped["armor"] else 16))
            self.emit(w,"player_combat",f"{a.name} "+("secured the road and recovered salvage." if success else "retreated from the encounter."),(t.threat_event,))
            if success and (t.id,"patrol") in w._active:
                q=w.quests[w._active[(t.id,"patrol")]]
                w._close(q,"cancelled",f"{t.name} withdrew the patrol request after the road was secured.",(self.event,))
        elif op=="claim":
            qid=integer(command["quest"],1,len(w.quests),"quest")
            q=w.quests[qid]
            r=w.scenario.rules.quests
            if q.status!="open" or q.town!=self.location or w.day>q.deadline or a.health<r.assignment_health or a.energy<r.assignment_energy:
                raise ValueError("Quest unavailable")
            donor=0
            if q.kind=="relief":
                pop=w._residents()
                donors=[d for d in w.towns.values() if d.id!=t.id and d.food>r.donor_offer_days*len(pop[d.id])]
                if not donors: raise ValueError("No relief donor")
                donor=max(donors,key=lambda d:(d.food-r.donor_offer_days*len(pop[d.id]),-d.id)).id
            q.agent,q.status,q.due,q.donor=a.id,"accepted",w.day+r.duration_days,donor
            q.accepted=w._emit("quest_accepted",t.id,(a.id,),(q.opening,),f"{a.name} accepted the {q.kind} request.",q.id)
            self.quest,self.event=q.id,q.accepted
        self.last_day=w.day
        return self.view(w)

    def view(self,w):
        if not self.actor:
            return {"enabled":True,"player":None}
        a=w.agents[self.actor]
        result=self.snapshot()
        result.update(name=a.name,alive=a.alive,health=a.health,energy=a.energy,gold=a.gold,reputation=a.reputation,
                      can_act=a.alive and not self.journey and not self.quest and self.last_day!=w.day,
                      available=[q.id for q in w.quests.values() if q.status=="open" and q.town==self.location])
        return {"enabled":True,"player":result}


def restore_adventure(w,data):
    a=Adventure()
    if not isinstance(data,dict) or set(data)!=set(a.snapshot()):
        raise ValueError("Invalid adventure state")
    for key,limit in (("actor",len(w.agents)),("location",len(w.towns)),("event",len(w.events)),("quest",len(w.quests))):
        setattr(a,key,integer(data[key],0,limit,key))
    a.last_day=integer(data["last_day"],-1,w.day,"last day")
    if not a.actor:
        if data!=a.snapshot(): raise ValueError("Unjoined adventure state")
        return a
    if not a.location or not a.event or w.events[a.event-1].actors!=(a.actor,) or not (w.events[a.event-1].kind.startswith(("player_","quest_")) or w.events[a.event-1].kind=="exploration_started") or w.agents[a.actor].age<16:
        raise ValueError("Invalid avatar linkage")
    if not isinstance(data["inventory"],dict) or set(data["inventory"])!=set(ITEMS): raise ValueError("Invalid inventory")
    a.inventory={k:integer(v,0,1 if k in ("blade","armor") else 99,k) for k,v in data["inventory"].items()}
    if not isinstance(data["equipped"],dict) or set(data["equipped"])!=set(a.equipped) or any(type(v) is not bool or (v and not a.inventory[k]) for k,v in data["equipped"].items()):
        raise ValueError("Invalid equipment")
    a.equipped=dict(data["equipped"])
    if not isinstance(data["visited"],list) or len(data["visited"])>len(w.towns): raise ValueError("Invalid visits")
    a.visited=[integer(v,1,len(w.towns),"visit") for v in data["visited"]]
    if len(set(a.visited))!=len(a.visited) or any(v not in w.geo.discovered for v in a.visited) or a.inventory["relic"]!=len(a.visited):
        raise ValueError("Invalid visit linkage")
    if a.actor in w.geo.busy(): raise ValueError("Avatar already busy")
    assigned=[q.id for q in w.quests.values() if q.status=="accepted" and q.agent==a.actor]
    if assigned!=([a.quest] if a.quest else []) or (a.quest and (w.quests[a.quest].town!=a.location or a.event!=w.quests[a.quest].accepted)):
        raise ValueError("Invalid avatar quest")
    j=data["journey"]
    if j is not None:
        if a.quest or not isinstance(j,dict) or set(j)!={"kind","origin","target","start","event"} or j["kind"] not in ("travel","explore"):
            raise ValueError("Invalid journey")
        origin=integer(j["origin"],1,len(w.towns),"origin")
        target=integer(j["target"],1,len(w.towns),"target")
        start=integer(j["start"],0,w.day,"start")
        event=integer(j["event"],1,len(w.events),"event")
        e=w.events[event-1]
        if origin!=a.location or (origin==target)!=(j["kind"]=="explore") or e.actors!=(a.actor,) or e.day!=start or e.town!=origin or e.kind!=("exploration_started" if j["kind"]=="explore" else "player_departed") or start!=a.last_day:
            raise ValueError("Invalid journey linkage")
        a.journey=dict(j)
        duration=w.geo.duration(a.path(w))
        if w.day-start>=duration*(2 if j["kind"]=="explore" else 1): raise ValueError("Overdue journey")
    return a
