"""Read-only presentation of typed, recorded Genesis interactions.

No inference service, genre-specific combat logic, or invented world state.
Only single effects with verifiable semantics can receive activity cues.
"""


def activity_kind(rule):
    if len(rule["effects"]) != 1:
        return None
    effect = rule["effects"][0]
    op, side, attr, value = (effect[k] for k in ("op", "side", "attr", "value"))
    if op == "emit" and rule["target"]:
        return "conversation"
    if op == "transfer":
        return "exchange"
    if op == "convert" and effect["type"] != rule[side]:
        return "conversion"
    if op == "add" and attr == "health":
        if side == "target" and rule["target"] and value < 0:
            return "combat"
        if value > 0:
            return "aid" if side == "target" else "recovery"
    if op == "add" and side == "actor" and not rule["target"] and value > 0:
        return "production"
    return None


def _person(e, types):
    return {"id": e["id"], "type": e["type"], "label": types[e["type"]]["label"],
            "x": e["x"], "y": e["y"]}


def _dialogue(a, b, types):
    """Template speech reports only facts from the recorded pre-action state."""
    left, right = _person(a, types), _person(b, types)
    common = set(a["attrs"]) & set(b["attrs"])
    # Prefer broadly understood needs, otherwise use a stable authored field.
    field = next((key for key in ("health", "supplies", "grain", "energy", "charge") if key in common),
                 min(common, default=None))
    if field:
        readable = field.replace("_", " ")
        lines = (f"My {readable}: {a['attrs'][field]}. How are you doing?",
                 f"My {readable}: {b['attrs'][field]}.")
    else:
        lines = (f"Hello, {right['label']}.", f"Hello, {left['label']}.")
    return [{"speaker": p["id"], "label": p["label"], "text": line}
            for p, line in zip((left, right), lines)]


def activity_view(event, rule, kind, types):
    """Derive bounded observations from retained event evidence, or nothing."""
    recorded = event.get("participants")
    if not recorded or activity_kind(rule) != kind:
        return None
    a, b = recorded["actor"], recorded["target"]
    effect = rule["effects"][0]
    left, right = _person(a, types), _person(b, types) if b else None
    changes = {c["id"]: c for c in event["changes"]}
    source, dest = left, right
    amount, attribute, detail, dialogue = 0, "", "", []

    def delta(e, attr):
        """Single typed effect; absent or incompatible changes never imply gain."""
        c = changes.get(e["id"])
        if not c or c["before"] != e or not c["after"] or c["after"]["type"] != e["type"]:
            return 0
        return c["after"]["attrs"][attr] - e["attrs"][attr]

    if kind == "conversation":
        if b is None or changes:
            return None
        dialogue = _dialogue(a, b, types)
        detail = f"{left['label']} #{left['id']} and {right['label']} #{right['id']} spoke."
    elif kind == "exchange":
        attribute = effect["attr"]
        sender, receiver = (a, b) if effect["side"] == "actor" else (b, a)
        amount = -delta(sender, attribute)
        if amount <= 0 or amount != delta(receiver, attribute) or amount > effect["value"]:
            return None
        source, dest = _person(sender, types), _person(receiver, types)
        detail = f"{source['label']} #{source['id']} transferred {amount} {attribute} to {dest['label']} #{dest['id']}."
    elif kind == "conversion":
        subject = a if effect["side"] == "actor" else b
        c = changes.get(subject["id"])
        if not c or c["before"] != subject or not c["after"] or c["after"]["type"] != effect["type"] or c["after"]["type"] == subject["type"]:
            return None
        dest = _person(subject, types)
        detail = f"{dest['label']} #{dest['id']} became {types[effect['type']]['label']}."
    else:
        subject = a if effect["side"] == "actor" else b
        attribute = effect["attr"]
        amount = delta(subject, attribute)
        if kind == "combat":
            amount = -amount
            if amount <= 0 or amount > -effect["value"]:
                return None
            detail = f"{left['label']} #{left['id']} hit {right['label']} #{right['id']} (−{amount} health)."
        else:
            if amount <= 0 or amount > effect["value"]:
                return None
            dest = _person(subject, types)
            if kind == "aid":
                detail = f"{left['label']} #{left['id']} helped {dest['label']} #{dest['id']} (+{amount} health)."
            else:
                detail = f"{dest['label']} #{dest['id']} gained {amount} {attribute}."
    return {"id": event["id"], "day": event["day"], "hour": event["hour"],
            "rule": event["rule"], "kind": kind, "actor": left, "target": right,
            "source": source, "destination": dest, "amount": amount,
            "attribute": attribute, "detail": detail, "dialogue": dialogue}
