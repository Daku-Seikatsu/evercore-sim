"""Deterministic daily simulation. Events form a causal DAG, not generated lore."""
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
import random
from .model import Agent, Town, Quest, Event
from .scenario import Scenario, integer, ROLES
from .rules import MAX_FOOD
from .challenges import definitions,scheduled,resolve
from .systems import SystemState

SCHEMA = 2
MAX_DAY = 365_000
MAX_EVENTS = 1_000_000
MAX_ADVANCE = 36_500
MAX_RECORDS = 200_000
TERMINAL = ("completed", "failed", "expired", "cancelled")
KINDS = ("relief", "patrol")
NAMES = ("Iona", "Marek", "Tala", "Oren", "Sera", "Nilo", "Asha", "Bram", "Lyra", "Cato",
         "Vela", "Rian", "Edda", "Finn", "Nera", "Jori", "Mira", "Dain", "Soli", "Runa")

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)

class World:
    """Single-writer simulation. No wall clock, network or LLM in the core."""
    def __init__(self, scenario=None, seed=42):
        self.scenario = scenario or Scenario.demo()
        self.seed = integer(seed, 0, 2**63 - 1, "seed")
        self.day = 0
        self.systems=SystemState(self.scenario.systems,len(self.scenario.towns)) if self.scenario.systems else None
        self.towns = {}
        self.agents = {}
        self.quests = {}
        self.events = []
        self._active = {}
        self._next_agent = 1
        self._next_quest = 1
        self._rng = random.Random(self.seed)
        from .trade import initial_routes
        self.routes = initial_routes(self.scenario)
        from .geography import Geography
        self.geo = Geography(self.scenario,self.seed) if self.scenario.spatial_enabled else None
        from .society import Society
        self.society=Society(self.seed) if self.scenario.society_enabled else None
        from .adventure import Adventure
        self.adventure = Adventure() if self.scenario.adventure_enabled else None
        for i, spec in enumerate(self.scenario.towns, 1):
            self.towns[i] = Town(i, spec.name, spec.fertility, spec.population * spec.food_days, spec.treasury)
            for n in range(spec.population):
                # At least one capable NPC per settlement; more farmers than other roles.
                role = ("farmer", "farmer", "farmer", "adventurer", "merchant",
                        "guard", "artisan")[n % 7]
                if spec.sector in ("mining","manufacturing","technology"): role=("farmer","farmer","artisan","adventurer","merchant","guard","artisan")[n%7]
                elif spec.sector in ("agriculture","fishing"): role=("farmer","farmer","farmer","farmer","merchant","guard","artisan")[n%7]
                self._new_agent(i, role, self._rng.randrange(18, 61))
            self._emit("settled", i, summary=f"{spec.name} was founded with {spec.population} residents.")

    def _new_agent(self, town, role, age, parents=()):
        aid = self._next_agent
        self._next_agent += 1
        a = Agent(aid, f"{NAMES[self._rng.randrange(len(NAMES))]} {aid}", town, role, age,
                  courage=self._rng.randrange(20, 91), skill=self._rng.randrange(25, 91), parents=parents)
        self.agents[aid] = a
        return a

    def _emit(self, kind, town, actors=(), causes=(), summary="", quest=0):
        if len(self.events) >= MAX_EVENTS:
            raise ValueError("event history limit reached; archive before continuing")
        parents = tuple(dict.fromkeys(c for c in causes if c))
        if any(not 1 <= c <= len(self.events) for c in parents):
            raise ValueError("event causes must refer to earlier events")
        e = Event(len(self.events)+1, self.day, kind, town, tuple(actors), parents, summary, quest)
        self.events.append(e)
        for aid in actors:
            a = self.agents[aid]
            a.memory = (a.memory + [e.id])[-16:]
        return e.id

    def _residents(self):
        result = {tid: [] for tid in self.towns}
        for a in self.agents.values():
            if a.alive:
                result[a.town].append(a)
        return result

    def _weather_and_threats(self, t):
        r = self.scenario.rules.climate
        if t.drought:
            t.drought -= 1
            if not t.drought:
                self._emit("rain_returns", t.id, causes=(t.weather_event,), summary=f"Rain returned to {t.name}.")
        elif self._rng.randrange(1000) < self.scenario.drought_chance:
            t.drought = self._rng.randrange(r.drought_min_days, r.drought_max_days+1)
            t.weather_event = self._emit("drought", t.id, summary=f"A drought struck {t.name}; harvests will shrink.")
        if not t.threat and self._rng.randrange(1000) < self.scenario.raid_chance:
            t.threat = self._rng.randrange(r.raid_min_threat,r.raid_max_threat+1)
            lost = t.food // r.raid_loss_divisor
            t.food -= lost
            t.threat_event = self._emit("road_raid", t.id, summary=f"Road raiders took {lost} food from {t.name}.")

    def _work_and_feed(self, t, people, busy):
        r = self.scenario.rules
        # One action per resident per day; questing residents cannot also work.
        workers = [a for a in people if a.id not in busy and a.age >= 16]
        for a in workers:
            threshold=self.society.rest_threshold(self,a,r.agents.rest_threshold) if self.society else r.agents.rest_threshold
            if a.energy < threshold:
                a.action = "rest"
                a.energy = min(100, a.energy + r.agents.rest_gain)
            else:
                a.action = f"work:{a.role}"
                a.energy = max(0, a.energy - r.agents.work_energy_cost)
                if a.role == "farmer":
                    output = (r.economy.farm_base_yield + a.skill // r.economy.farm_skill_divisor) * t.fertility // 100
                    t.food += max(0, output // r.climate.drought_yield_divisor if t.drought else output)
                elif a.role == "merchant" and not t.threat:
                    # Outside trade creates limited documented income.
                    t.treasury += min(r.economy.merchant_income, max(0, 1_000_000-t.treasury))
                elif a.role == "guard" and t.threat:
                    t.threat = max(1, t.threat - 1)
        # Spoilage and warehouse ceiling avoid unbounded stockpiles.
        t.food = min(t.food, max(10, len(people)*r.economy.warehouse_days))
        for a in people:
            if t.food:
                t.food -= 1
                a.health = min(100, a.health + r.economy.fed_health_gain)
            else:
                a.health = max(1, a.health - r.economy.hunger_damage)  # acute scarcity hurts, but not permanent extinction
            if a.id in busy:
                a.action = self.geo.activity(a.id) if self.geo else "quest"
                a.energy = max(0, a.energy - r.agents.quest_energy_cost)
            elif a.age < 16:
                a.action = "grow"
        # Bounded reciprocal social links, independent of story scripting.
        if self.day % r.agents.social_interval == 0 and len(people) > 1:
            a, b = self._rng.sample(people, 2)
            if len(a.relations) < 12 and len(b.relations) < 12 or b.id in a.relations:
                previous=a.relations.get(b.id,0)
                value = min(100, previous + r.agents.affinity_gain)
                a.relations[b.id] = b.relations[a.id] = value
                if self.society and (previous<50<=value or previous<85<=value):
                    kind="friendship_formed" if previous<50 else "friendship_deepened"
                    self._emit(kind,t.id,(a.id,b.id),tuple(a.memory[-1:]+b.memory[-1:]),f"{a.name} and {b.name} grew closer through daily interactions (affinity {value}).")

    def _issue(self, kind, t, cause):
        r = self.scenario.rules.quests
        custom=definitions(self.scenario).get(kind)
        if kind not in KINDS and not custom:
            raise ValueError("unsupported quest kind")
        if (kind=="relief" and not r.relief_enabled) or (kind=="patrol" and not r.patrol_enabled):
            return
        key = (t.id, kind)
        if key in self._active or t.treasury < r.minimum_treasury:
            return
        reward = min(t.treasury, custom.reward if custom else r.relief_reward if kind == "relief" else r.patrol_reward)
        qid = self._next_quest
        self._next_quest += 1
        t.treasury -= reward  # escrow, never create quest rewards from nothing
        e = self._emit("quest_opened", t.id, causes=(cause,), quest=qid,
            summary=f"{t.name} offers {reward} gold for {custom.title if custom else 'food relief' if kind == 'relief' else 'a road patrol'}.")
        self.quests[qid] = Quest(qid, kind, t.id, cause, reward, self.day, self.day+r.deadline_days, e)
        self._active[key] = qid

    def _detect_needs(self, t, people):
        r = self.scenario.rules.quests
        low = (not self.scenario.challenges or r.relief_enabled) and t.food < max(1, len(people)) * r.shortage_days
        if people and low:
            if not t.shortage_event:
                causes = (t.weather_event if t.drought else 0, t.threat_event if t.threat else 0)
                t.shortage_event = self._emit("food_shortage", t.id, causes=causes,
                    summary=f"{t.name} has less than {'two' if r.shortage_days==2 else r.shortage_days} days of food.")
            # Quest retry cooldown via staggered day, even after failure.
            if self.events[t.shortage_event-1].day == self.day or self.day % r.retry_interval == t.id % r.retry_interval:
                self._issue("relief", t, t.shortage_event)
        elif t.shortage_event and t.food >= len(people)*r.recovery_days:
            self._emit("shortage_ended", t.id, causes=(t.shortage_event,),
                summary=f"Food reserves in {t.name} recovered.")
            t.shortage_event = 0
        if t.threat and (self.events[t.threat_event-1].day == self.day or self.day % r.retry_interval == t.id % r.retry_interval):
            self._issue("patrol", t, t.threat_event)

    def _close(self, q, status, detail, extra=()):
        t = self.towns[q.town]
        actors = (q.agent,) if q.agent else ()
        a = self.agents.get(q.agent)
        if status == "completed" and a and a.alive:
            a.gold += q.reward
            a.reputation = min(100, a.reputation + self.scenario.rules.quests.reputation_gain)
        else:
            t.treasury += q.reward
        q.status = status
        q.outcome = self._emit(f"quest_{status}", q.town, actors, (q.accepted or q.opening, *extra),
            detail, q.id)
        if self.adventure: self.adventure.quest_closed(self,q)
        del self._active[(q.town, q.kind)]

    def _quest_tick(self, pop):
        r = self.scenario.rules.quests
        busy = {self.quests[qid].agent for qid in self._active.values() if self.quests[qid].status == "accepted"}
        if self.geo: busy |= self.geo.busy()
        for qid in sorted(tuple(self._active.values())):
            q = self.quests[qid]
            t = self.towns[q.town]
            custom=definitions(self.scenario).get(q.kind)
            problem = self.agents[self.events[q.cause-1].actors[0]].alive if custom else bool(t.shortage_event) if q.kind == "relief" else bool(t.threat)
            if not problem:
                self._close(q, "cancelled", f"{t.name}'s request was withdrawn; the problem no longer exists.")
                continue
            if self.day > q.deadline:
                self._close(q, "expired" if q.status == "open" else "failed", f"The request from {t.name} ran out of time.")
                continue
            if q.status == "open":
                if self.adventure and self.adventure.actor and self.agents[self.adventure.actor].alive and q.created==self.day:
                    continue
                # Any capable local or visiting adventurer can act without a player.
                eligible = [a for people in pop.values() for a in people if a.age >= 16
                    and (custom or a.role in ("adventurer", "merchant", "guard")) and a.id not in busy and (not self.adventure or a.id not in self.adventure.reserved())
                    and a.health >= r.assignment_health and a.energy >= r.assignment_energy]
                if not eligible:
                    continue
                if q.kind == "relief":
                    donors = [d for d in self.towns.values() if d.id != t.id and d.food > r.donor_offer_days*len(pop[d.id])]
                    if not donors:
                        continue
                    donor = max(donors, key=lambda d: (d.food-r.donor_offer_days*len(pop[d.id]), -d.id))
                    q.donor = donor.id
                a = max(eligible, key=lambda a: (((a.skill*2 if custom.approach=="skill" else a.courage*2 if custom.approach=="courage" else a.reputation*2+a.skill) if custom else a.courage + a.skill + a.reputation) + a.energy//2
                    - (0 if a.town == t.id else r.distance_penalty) + (self.society.quest_bonus(self,a,q) if self.society else 0), -a.id))
                q.agent, q.status, q.due = a.id, "accepted", self.day+r.duration_days
                busy.add(a.id)
                q.accepted = self._emit("quest_accepted", t.id, (a.id,), (q.opening,),
                    f"{a.name} accepted the {q.kind} request from {t.name}.", q.id)
                continue
            if self.day < q.due or (self.geo and not self.geo.quest_ready(self,q)):
                continue
            a = self.agents[q.agent]
            if not a.alive or a.health < r.completion_health:
                self._close(q, "failed", f"{a.name} could not finish the request.")
            elif custom:
                resolve(self,q,custom,a)
            elif q.kind == "relief":
                arrival=self._emit("quest_arrived",t.id,(a.id,),(q.accepted,),f"{a.name} reached {t.name} via the donor settlement.",q.id) if self.geo else 0
                donor = self.towns[q.donor]
                cargo = min(max(0, donor.food-r.donor_keep_days*len(pop[donor.id])), max(1, len(pop[t.id]))*r.convoy_days, MAX_FOOD-t.food)
                if cargo < max(1, len(pop[t.id])):
                    self._close(q, "failed", f"{a.name} found too little surplus food in {donor.name}.", (arrival,))
                else:
                    donor.food -= cargo
                    t.food += cargo
                    transfer = self._emit("food_delivered", t.id, (a.id,), (q.accepted,arrival),
                        f"{a.name} delivered {cargo} food from {donor.name} to {t.name}.", q.id)
                    self._close(q, "completed", f"{a.name} earned {q.reward} gold for the relief convoy.", (transfer,))
                    if t.shortage_event and t.food >= len(pop[t.id])*r.recovery_days:
                        self._emit("shortage_ended", t.id, causes=(t.shortage_event, transfer),
                            summary=f"The relief convoy restored food reserves in {t.name}.")
                        t.shortage_event = 0
            else:
                arrival=self._emit("quest_arrived",t.id,(a.id,),(q.accepted,),f"{a.name} reached the patrol location at {t.name}.",q.id) if self.geo else 0
                if a.courage + a.skill + self._rng.randrange(60) >= t.threat + r.patrol_difficulty:
                    t.threat = 0
                    cleared = self._emit("road_secured", t.id, (a.id,), (q.accepted, t.threat_event, arrival),
                        f"{a.name} reopened the roads around {t.name}.", q.id)
                    self._close(q, "completed", f"{a.name} earned {q.reward} gold for securing the roads.", (cleared,))
                else:
                    a.health = max(1, a.health-r.patrol_failure_damage)
                    self._close(q, "failed", f"{a.name} retreated from the dangerous road.", (arrival,))
        return busy

    def _generations(self, pop):
        if self.day % self.scenario.days_per_year:
            return
        r = self.scenario.rules.demography
        living = sum(map(len, pop.values()))
        for tid, people in pop.items():
            t = self.towns[tid]
            for a in people:
                a.age += 1
                if a.age == 16:
                    a.role = ROLES[(a.id + tid) % len(ROLES)]
                    self._emit("coming_of_age", tid, (a.id,), tuple(a.memory[-1:]),
                        f"{a.name} came of age and became a {a.role}.")
                if a.age >= 65 and self._rng.randrange(100) < min(100, (a.age-64)*5):
                    a.alive = False
                    t.treasury += a.gold
                    a.gold = 0
                    living -= 1
                    self._emit("death", tid, (a.id,), tuple(a.memory[-1:]), f"{a.name} died of old age.")
            # Workers adapt their professions when their community is in need.
            workers = [a for a in people if a.alive and a.age >= 16]
            farmers = sum(a.role == "farmer" for a in workers)
            if not self.society and r.adapt_professions and t.shortage_event and farmers*2 < len(workers):
                candidates = [a for a in workers if a.role in ("artisan","merchant")]
                if candidates:
                    a = max(candidates, key=lambda a: (a.skill, -a.id))
                    old = a.role
                    a.role = "farmer"
                    self._emit("profession_changed", tid, (a.id,), (t.shortage_event,),
                        f"{a.name} left {old} work to grow food during the shortage.")
            adults = [a for a in people if a.alive and 20 <= a.age <= 42]
            households=self.society.family_parents(tid,adults) if self.society else None
            # Population recovery with bounded growth; parentage is a simulated family record.
            count = min(max(1, len(people)//r.birth_divisor), self.scenario.max_population-living)
            for _ in range(max(0, count)):
                if len(adults) < 2 or (self.society and not households) or t.food < len(people) or len(self.agents) >= MAX_RECORDS:
                    break
                parents = self._rng.choice(households) if self.society else tuple(a.id for a in self._rng.sample(adults, 2))
                child = self._new_agent(tid, "artisan", 0, parents)
                living += 1
                self._emit("birth", tid, (*parents, child.id), causes=(self.society.households[parents[0]].event,) if self.society else (), summary=f"{child.name} was born in {t.name}.")
            # Small migration influx prevents a once-extinct settlement staying empty forever.
            survivors = sum(a.alive for a in people)
            if survivors < r.migration_floor and living < self.scenario.max_population and len(self.agents) < MAX_RECORDS:
                a = self._new_agent(tid, "farmer", 20)
                living += 1
                self._emit("migration", tid, (a.id,), summary=f"{a.name} settled in {t.name}.")

    def advance(self, days=1):
        integer(days, 0, MAX_ADVANCE, "days")
        if self.day+days > MAX_DAY:
            raise ValueError("maximum world day exceeded")
        for _ in range(days):
            if self.systems and self.systems.stopped(self):break
            self.day += 1
            pop = self._residents()
            for t in self.towns.values():
                self._weather_and_threats(t)
            busy = {self.quests[qid].agent for qid in self._active.values() if self.quests[qid].status == "accepted"}
            if self.geo: busy |= self.geo.busy()
            if self.adventure: busy |= self.adventure.busy()
            for t in self.towns.values():
                self._work_and_feed(t, pop[t.id], busy)
                self._detect_needs(t, pop[t.id])
                if self.scenario.challenges: scheduled(self,t,pop[t.id])
            if self.systems:self.systems.tick(self,pop,busy)
            if self.adventure: self.adventure.tick(self)
            if self.geo: self.geo.tick(self,pop)
            if self.routes:
                from .trade import tick_trade
                tick_trade(self,pop)
            self._quest_tick(pop)
            self._generations(pop)
            if self.society:self.society.tick(self)
        return self.summary()

    def transfer_food(self, source, target, amount):
        """Trusted host intervention; conserves food and records a factual event."""
        if self.systems and self.systems.stopped(self):raise ValueError("Scenario ended")
        integer(source, 1, len(self.towns), "source")
        integer(target, 1, len(self.towns), "target")
        integer(amount, 1, 10_000, "amount")
        if source == target:
            raise ValueError("source and target must differ")
        a, b = self.towns[source], self.towns[target]
        if a.food < amount or b.food+amount > MAX_FOOD or len(self.events) >= MAX_EVENTS:
            raise ValueError("transfer unavailable")
        a.food -= amount
        b.food += amount
        return self._emit("host_food_transfer", target, causes=(b.shortage_event,),
            summary=f"A host-directed relief transfer moved {amount} food from {a.name} to {b.name}.")

    def summary(self):
        pop = self._residents()
        return {"schema": 8 if self.systems else 7 if self.scenario.challenges else 6 if self.adventure else 5 if self.society else 4 if self.geo else 3 if self.routes else SCHEMA, "rules": self.scenario.rules.name, "world": self.scenario.name, "seed": self.seed, "day": self.day,
            **({"challenge_templates":[asdict(c) for c in self.scenario.challenges]} if self.scenario.challenges else {}),
            "population": sum(map(len, pop.values())), "historical_agents": len(self.agents),
            "events": len(self.events), "quests": dict(Counter(q.status for q in self.quests.values())),
            "towns": [{**asdict(t), **({"sector":self.scenario.towns[t.id-1].sector} if self.scenario.towns[t.id-1].sector else {}), "population": len(pop[t.id])} for t in self.towns.values()]}

    def explain(self, event_id, limit=100):
        integer(event_id, 1, len(self.events), "event ID")
        integer(limit, 1, 1000, "limit")
        seen, stack = set(), [event_id]
        while stack and len(seen) < limit:
            i = stack.pop()
            if i not in seen:
                seen.add(i)
                stack.extend(self.events[i-1].causes)
        return {"events": [asdict(self.events[i-1]) for i in sorted(seen)], "truncated": bool(stack)}

    def chronicle(self, limit=10):
        integer(limit, 1, 1000, "limit")
        # Each story uses real event IDs. No invented explanations or outcomes.
        recent = [q for q in reversed(self.quests.values()) if q.outcome][:limit]
        return [{"title": f"{self.towns[q.town].name}: {q.kind} — {q.status}",
                 "quest": q.id, **self.explain(q.outcome)} for q in recent]

    def query_agents(self, **filters):
        from .observations import agents
        return agents(self, **filters)

    def query_quests(self, **filters):
        from .observations import quests
        return quests(self, **filters)

    def query_events(self, **filters):
        from .observations import events
        return events(self, **filters)

    def get_agent(self, id):
        from .observations import agent
        result=agent(self,id)
        if self.systems and self.scenario.systems.specialties:
            result["specialty"]=self.systems.specialty(self.agents[id])
        return result

    def get_quest(self, id):
        from .observations import quest
        return quest(self,id)

    def get_society(self):
        return {"enabled":False} if not self.society else {"enabled":True,**self.society.view(self)}

    def get_social_agent(self,id):
        if not self.society:raise ValueError("Living Societies is not enabled")
        return self.society.agent(self,self.agents[integer(id,1,len(self.agents),"agent ID")])

    def get_adventure(self):
        return self.adventure.view(self) if self.adventure else {"enabled":False}

    def adventure_action(self,command):
        if self.systems and self.systems.stopped(self):raise ValueError("Scenario ended")
        if not self.adventure: raise ValueError("Living Adventures is not enabled")
        return self.adventure.action(self,command)

    def story_arcs(self,limit=10,town=None):
        from .narrative import story_arcs
        return story_arcs(self,limit,town)

    def rumors(self,town=None,limit=12):
        from .narrative import rumors
        return rumors(self,town,limit)

    def dialogue(self,actor,topic="auto",question=""):
        from .narrative import dialogue_context,render
        return render(dialogue_context(self,actor,topic,question))

    def narrate_arc(self,arc):
        from .narrative import arc_context,render
        return render(arc_context(self,arc))

    def get_systems(self):
        return self.systems.view(self) if self.systems else {"enabled":False}

    def political_action(self,command):
        if not self.systems or not self.systems.politics:raise ValueError("Politics disabled")
        if self.systems.stopped(self):raise ValueError("Scenario ended")
        return self.systems.politics.action(self,command)

    def transfer_resource(self,source,target,resource,amount):
        if not self.systems:raise ValueError("Custom systems disabled")
        if self.systems.stopped(self):raise ValueError("Scenario ended")
        return self.systems.transfer(self,source,target,resource,amount)

    def snapshot(self):
        data = {"schema": 8 if self.systems else 7 if self.scenario.challenges else 6 if self.adventure else 5 if self.society else 4 if self.geo else 3 if self.routes else SCHEMA, "scenario": self.scenario.to_dict(), "seed": self.seed, "day": self.day,
            "rng": self._rng.getstate(), "agents": [asdict(a) for a in self.agents.values()],
            "towns": [asdict(t) for t in self.towns.values()],
            "quests": [asdict(q) for q in self.quests.values()], "events": [asdict(e) for e in self.events]}
        if self.systems:data["systems"]=self.systems.snapshot()
        if self.adventure: data["adventure"]=self.adventure.snapshot()
        if self.society: data["society"]=self.society.snapshot()
        if self.geo: data["geography"]=self.geo.snapshot()
        if self.routes: data["routes"] = [asdict(r) for r in self.routes]
        return data

    def digest(self):
        return sha256(canonical(self.snapshot()).encode()).hexdigest()

    @classmethod
    def restore(cls, data):
        from .validation import restore_world
        return restore_world(cls, data)
