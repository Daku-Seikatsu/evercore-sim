"""Untrusted snapshot validation; no pickle or object deserialization."""
from dataclasses import fields
from .engine import SCHEMA, MAX_DAY, MAX_EVENTS, MAX_RECORDS, KINDS, TERMINAL
from .model import Agent, Town, Quest, Event
from .scenario import Scenario, integer, label, ROLES
from .rules import MAX_FOOD
from .challenges import definitions

def _record(cls, raw):
    if not isinstance(raw, dict) or set(raw) != {f.name for f in fields(cls)}:
        raise ValueError(f"invalid {cls.__name__} fields")
    return cls(**raw)

def _sequence(x, limit, name):
    if not isinstance(x, (list, tuple)) or len(x) > limit:
        raise ValueError(f"invalid {name} list")
    return x

def _ref(value, obj, name, zero=False):
    if type(value) is not int or not (value in obj or (zero and value == 0)):
        raise ValueError(f"invalid {name} reference")
    return value

def restore_world(cls, data):
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] not in (1,SCHEMA,3,4,5,6,7,8):
        raise ValueError("unsupported snapshot schema")
    expected={"schema","scenario","seed","day","rng","agents","towns","quests","events"}
    if data["schema"] == 3 or (data["schema"] in (4,5,6,7,8) and "routes" in data): expected.add("routes")
    if data["schema"] == 4 or (data["schema"] in (5,6,7,8) and "geography" in data): expected.add("geography")
    if data["schema"] == 5 or (data["schema"] in (6,7,8) and "society" in data): expected.add("society")
    if data["schema"] == 6 or (data["schema"] in (7,8) and "adventure" in data): expected.add("adventure")
    if data["schema"]==8: expected.add("systems")
    if set(data) != expected:
        raise ValueError("unsupported snapshot schema")
    # Schema 1 used implicit balanced settings. Do not rewrite the caller's data.
    scenario = data["scenario"]
    if not isinstance(scenario,dict):
        raise ValueError("invalid snapshot scenario")
    if data["schema"] == 1 and "rules" in scenario:
        raise ValueError("schema 1 cannot contain rules")
    if data["schema"] >= SCHEMA and "rules" not in scenario:
        raise ValueError("schema 2 requires an embedded rule pack")
    w = cls.__new__(cls)
    w.scenario = Scenario.from_dict(scenario)
    if w.scenario.trade_enabled != ("routes" in data) or w.scenario.spatial_enabled != ("geography" in data) or w.scenario.society_enabled != ("society" in data) or w.scenario.adventure_enabled != ("adventure" in data) or (data["schema"]!=8 and bool(w.scenario.challenges) != (data["schema"]==7)) or bool(w.scenario.systems)!=(data["schema"]==8):
        raise ValueError("feature schema mismatch")
    rules = w.scenario.rules
    w.seed = integer(data["seed"], 0, 2**63-1, "seed")
    w.day = integer(data["day"], 0, MAX_DAY, "day")
    w.towns, w.agents, w.quests, w.events, w._active = {}, {}, {}, [], {}
    for i, raw in enumerate(_sequence(data["towns"], 32, "towns"), 1):
        t = _record(Town, raw)
        if i > len(w.scenario.towns) or type(t.id) is not int or t.id != i or t.name != w.scenario.towns[i-1].name or t.fertility != w.scenario.towns[i-1].fertility:
            raise ValueError("town mismatch")
        integer(t.fertility, 45, 200, "fertility")
        for name, maximum in (("food", MAX_FOOD), ("treasury", 10**12), ("drought", rules.climate.drought_max_days), ("threat", rules.climate.raid_max_threat)):
            integer(getattr(t, name), 0, maximum, name)
        w.towns[i] = t
    if len(w.towns) != len(w.scenario.towns):
        raise ValueError("town count mismatch")
    for i, raw in enumerate(_sequence(data["agents"], MAX_RECORDS, "agents"), 1):
        a = _record(Agent, raw)
        if type(a.id) is not int or a.id != i or a.role not in ROLES or type(a.alive) is not bool:
            raise ValueError("invalid agent identity")
        label(a.name, "agent")
        label(a.action, "action")
        _ref(a.town, w.towns, "town")
        integer(a.age, 0, 1000, "age")
        for name in ("health","energy","courage","skill","reputation"):
            integer(getattr(a, name), 0, 100, name)
        integer(a.gold, 0, 10**12, "gold")
        a.parents = tuple(_sequence(a.parents, 2, "parents"))
        if len(set(a.parents)) != len(a.parents):
            raise ValueError("duplicate parent")
        for p in a.parents:
            _ref(p, w.agents, "parent")
        a.memory = list(_sequence(a.memory, 16, "memory"))
        if not isinstance(a.relations, dict) or len(a.relations) > 12:
            raise ValueError("invalid relationships")
        rel = {}
        for k, v in a.relations.items():
            if type(k) not in (str, int):
                raise ValueError("invalid relationship ID")
            try:
                target = int(k)
            except ValueError as exc:
                raise ValueError("invalid relationship ID") from exc
            if target == i or str(target) != str(k) or target in rel:
                raise ValueError("invalid relationship target")
            rel[target] = integer(v, 0, 100, "relationship")
        a.relations = rel
        w.agents[i] = a
    if sum(a.alive for a in w.agents.values()) > w.scenario.max_population:
        raise ValueError("population cap violated")
    for a in w.agents.values():
        for target,value in a.relations.items():
            _ref(target, w.agents, "relationship")
            if w.agents[target].relations.get(a.id) != value:
                raise ValueError("asymmetric relationship")
    for i, raw in enumerate(_sequence(data["events"], MAX_EVENTS, "events"), 1):
        e = _record(Event, raw)
        if type(e.id) is not int or e.id != i:
            raise ValueError("invalid event ID")
        integer(e.day, w.events[-1].day if w.events else 0, w.day, "event day")
        _ref(e.town, w.towns, "event town")
        label(e.kind, "event kind")
        if not isinstance(e.summary, str) or len(e.summary) > 1000:
            raise ValueError("invalid event summary")
        actors = tuple(_sequence(e.actors, 16, "actors"))
        causes = tuple(_sequence(e.causes, 16, "causes"))
        for a in actors: _ref(a, w.agents, "actor")
        for c in causes: integer(c, 1, i-1, "cause")
        integer(e.quest, 0, MAX_EVENTS, "event quest")
        w.events.append(Event(e.id,e.day,e.kind,e.town,actors,causes,e.summary,e.quest))
    for a in w.agents.values():
        for m in a.memory:
            integer(m, 1, len(w.events), "memory event")
            if a.id not in w.events[m-1].actors:
                raise ValueError("unrelated memory event")
    for t in w.towns.values():
        for field, kind in (("weather_event","drought"),("shortage_event","food_shortage"),("threat_event","road_raid")):
            v = integer(getattr(t, field), 0, len(w.events), field)
            if v and (w.events[v-1].kind != kind or w.events[v-1].town != t.id):
                raise ValueError("town event mismatch")
        if (t.drought and not t.weather_event) or (t.threat and not t.threat_event):
            raise ValueError("missing town cause")
    assigned = set()
    custom=definitions(w.scenario)
    for i, raw in enumerate(_sequence(data["quests"], MAX_EVENTS, "quests"), 1):
        q = _record(Quest, raw)
        if type(q.id) is not int or q.id != i or q.kind not in (*KINDS,*custom) or q.status not in ("open","accepted",*TERMINAL):
            raise ValueError("invalid quest")
        _ref(q.town, w.towns, "quest town")
        _ref(q.agent, w.agents, "quest agent", True)
        _ref(q.donor, w.towns, "quest donor", True)
        integer(q.reward, 1, custom[q.kind].reward if q.kind in custom else rules.quests.relief_reward if q.kind=="relief" else rules.quests.patrol_reward, "reward")
        integer(q.created, 0, w.day, "created")
        integer(q.deadline, q.created+rules.quests.deadline_days, q.created+rules.quests.deadline_days, "deadline")
        integer(q.due, 0, q.deadline+rules.quests.duration_days, "due")
        for name in ("cause","opening","accepted","outcome"):
            integer(getattr(q,name), 1 if name in ("cause","opening") else 0, len(w.events), name)
        if q.cause >= q.opening or w.events[q.opening-1].kind != "quest_opened" or w.events[q.opening-1].quest != q.id or w.events[q.opening-1].causes != (q.cause,):
            raise ValueError("invalid quest origin")
        origin = w.events[q.cause-1]
        opened = w.events[q.opening-1]
        if origin.kind != (custom[q.kind].origin if q.kind in custom else "food_shortage" if q.kind=="relief" else "road_raid") or origin.town != q.town or opened.town != q.town or opened.day != q.created:
            raise ValueError("quest cause or opening mismatch")
        if q.kind in custom and (len(origin.actors)!=1 or origin.day!=q.created or w.agents[origin.actors[0]].town!=q.town or (custom[q.kind].sector!="any" and custom[q.kind].sector!=w.scenario.towns[q.town-1].sector)):
            raise ValueError("invalid custom incident linkage")
        if q.donor and (q.kind!="relief" or q.donor==q.town):
            raise ValueError("invalid relief donor")
        if q.accepted and (q.accepted <= q.opening or w.events[q.accepted-1].kind != "quest_accepted" or w.events[q.accepted-1].quest != i or w.events[q.accepted-1].actors != (q.agent,)):
            raise ValueError("invalid acceptance")
        if q.accepted:
            accepted = w.events[q.accepted-1]
            if not q.agent or accepted.town != q.town or accepted.causes != (q.opening,) or accepted.day+rules.quests.duration_days != q.due or accepted.day > q.deadline:
                raise ValueError("invalid quest acceptance timeline")
            if q.kind=="relief" and not q.donor:
                raise ValueError("accepted relief requires donor")
        elif q.agent or q.due or q.donor:
            raise ValueError("unaccepted quest has assignment data")
        if q.status in ("completed","failed","accepted") and not q.accepted:
            raise ValueError("quest resolution requires acceptance")
        if q.status=="expired" and q.accepted:
            raise ValueError("accepted quest cannot expire")
        if q.status in TERMINAL:
            if not q.outcome or q.outcome <= (q.accepted or q.opening) or w.events[q.outcome-1].kind != f"quest_{q.status}" or w.events[q.outcome-1].quest != i:
                raise ValueError("invalid quest outcome")
            outcome=w.events[q.outcome-1]
            if outcome.town != q.town or (q.accepted or q.opening) not in outcome.causes or outcome.actors != ((q.agent,) if q.agent else ()):
                raise ValueError("invalid quest outcome linkage")
        else:
            if (q.town,q.kind) in w._active or q.outcome:
                raise ValueError("invalid active quest")
            w._active[(q.town,q.kind)] = i
        if q.status == "open" and (q.agent or q.accepted or q.due):
            raise ValueError("open quest is assigned")
        if q.status == "accepted":
            if not q.agent or not q.accepted or not q.due or q.agent in assigned or (q.kind == "relief" and not q.donor):
                raise ValueError("invalid assigned quest")
            assigned.add(q.agent)
        w.quests[i] = q
    for e in w.events:
        _ref(e.quest, w.quests, "event quest", True)
    from .trade import restore_routes
    w.routes = restore_routes(w,data.get("routes",[]))
    from .geography import restore_geography
    w.geo=restore_geography(w,data["geography"]) if w.scenario.spatial_enabled else None
    from .society import restore_society
    w.society=restore_society(w,data["society"]) if w.scenario.society_enabled else None
    from .adventure import restore_adventure
    w.adventure=restore_adventure(w,data["adventure"]) if w.scenario.adventure_enabled else None
    from .systems import SystemState
    w.systems=SystemState.restore(w,data["systems"]) if w.scenario.systems else None
    # The standard RNG state is data-only, but validate structure before restoring.
    import random
    rng = _sequence(data["rng"], 3, "rng")
    if len(rng) != 3 or rng[0] != 3 or rng[2] is not None or len(_sequence(rng[1],625,"rng words")) != 625:
        raise ValueError("invalid RNG state")
    for n in rng[1][:-1]: integer(n,0,2**32-1,"rng word")
    integer(rng[1][-1],0,624,"rng index")
    w._rng = random.Random()
    w._rng.setstate((3,tuple(rng[1]),None))
    w._next_agent, w._next_quest = len(w.agents)+1,len(w.quests)+1
    return w
