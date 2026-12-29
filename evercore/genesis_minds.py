"""Deterministic, bounded individual agency for opt-in Genesis schema 4.

Traits and daily rhythms guide selection among existing actor-only movement
rules. No new effects, model calls, stock balances or executable input.
"""
import hashlib

TRAITS = ("curiosity", "sociability", "caution", "diligence")
MAX_MEMORY = 8
MAX_RELATIONS = 8
MAX_CONTACTS = 255
AFFINITY = {"conversation": 1, "exchange": 1, "aid": 2, "combat": -3}
MOVEMENT = ("approach", "wander", "disperse")
GOAL_STATUS = ("idle", "blocked", "moved", "stationary")


def movement_choice(rule):
    """Only voluntary actor-only movement; never suppress mixed/stock effects."""
    return all(e["op"] in MOVEMENT and e["side"] == "actor" for e in rule["effects"])


def _draw(seed, entity_id, salt, modulus):
    stamp = f"{seed}:mind:{entity_id}:{salt}".encode()
    return int.from_bytes(hashlib.sha256(stamp).digest()[:8], "big") % modulus


def idle_goal(stamp=0):
    return {"rule": "", "target": 0, "status": "idle", "stamp": stamp}


def new_mind(seed, entity_id, stamp=0):
    return {"id": entity_id,
            "traits": {k: _draw(seed, entity_id, k, 101) for k in TRAITS},
            "shift": _draw(seed, entity_id, "shift", 6),
            "goal": idle_goal(stamp), "memory": [], "relations": []}


def routine(mind, hour):
    """A staggered daily preference rhythm, not a literal need or time skip."""
    local = (hour - mind["shift"]) % 24
    if local < 6 or local >= 22:
        return "rest"
    if local < 14:
        return "work"
    if local < 18:
        return "social"
    return "explore"


def affinity(mind, other):
    return next((r["score"] for r in mind["relations"] if r["id"] == other), 0)


def target_order(seed, entity_id, mind, rule, target_id, distance):
    """Nearest eligible target first; use continuity, social ties and personal tie-breaks."""
    old = mind["goal"]
    continuation = old["rule"] == rule["id"] and old["target"] == target_id
    social = affinity(mind, target_id) * mind["traits"]["sociability"]
    return (distance, -int(continuation), -social,
            _draw(seed, entity_id, f"{rule['id']}:{target_id}", 2**32), target_id)


def preference(seed, mind, rule, target_id, hour):
    """Priority remains authoritative; individuality resolves competing same-priority routes."""
    traits = mind["traits"]
    phase = routine(mind, hour)
    ops = {e["op"] for e in rule["effects"]}
    if "approach" in ops:
        score = 80 + traits["diligence"] // 4 + (20 if phase == "work" else 0)
        if phase == "social":
            score += max(0, affinity(mind, target_id)) * traits["sociability"] // 500
    elif "disperse" in ops:
        score = 65 + traits["caution"] // 3 + (20 if phase == "rest" else 0)
    else:
        score = 30 + traits["curiosity"] // 2 + (25 if phase == "explore" else 0)
    if mind["goal"]["rule"] == rule["id"] and mind["goal"]["target"] == target_id:
        score += 8
    return (rule["priority"], score, _draw(seed,mind["id"],f"route:{rule['id']}:{target_id}",2**32))


def remember(minds, event, kind):
    """Only actual typed events are recorded; retain recent eight contacts per mind."""
    for side, other_side in (("actor", "target"), ("target", "actor")):
        n, other = event[side], event[other_side]
        mind = minds.get(n)
        if mind is None:
            continue
        memory = {"event": event["id"], "rule": event["rule"], "kind": kind,
                  "other": other, "side": side,
                  "stamp": event["day"]*24 + event["hour"]}
        mind["memory"] = (mind["memory"] + [memory])[-MAX_MEMORY:]
        if kind not in AFFINITY or other not in minds:
            continue
        prior = next((r for r in mind["relations"] if r["id"] == other), None)
        record = {"id": other, "score": max(-100, min(100, (prior["score"] if prior else 0) + AFFINITY[kind])),
                  "count": min(MAX_CONTACTS, (prior["count"] if prior else 0) + 1),
                  "last": event["id"]}
        records = [r for r in mind["relations"] if r["id"] != other] + [record]
        # Recency eviction retains bounded relationships even after journal trim.
        mind["relations"] = sorted(sorted(records, key=lambda r: (r["last"], r["id"]))[-MAX_RELATIONS:],
                                   key=lambda r: r["id"])
