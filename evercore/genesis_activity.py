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


CONTACT_KINDS = ("conversation", "exchange", "aid", "combat", "recovery", "conversion")


def contact_pair(event):
    """Identify a recorded pair, independent of the interaction direction."""
    participants = event.get("participants")
    if not participants or not participants["target"]:
        return None
    return tuple(sorted((participants["actor"]["id"], participants["target"]["id"])))


def _dialogue(a, b, types, contact=None):
    """Template speech uses recorded pre-action state and retained prior contact."""
    left, right = _person(a, types), _person(b, types)
    common = set(a["attrs"]) & set(b["attrs"])
    preferred = ("health", "supplies", "grain", "energy", "charge")
    fields = [field for field in preferred if field in common]
    fields.extend(sorted(common - set(fields)))
    prior = contact or {}
    talks = prior.get("conversation", 0)
    field = fields[talks % len(fields)] if fields else None
    if field:
        readable = field.replace("_", " ")
        lhs, rhs = a["attrs"][field], b["attrs"][field]
        if talks == 0:
            lines = (f"My {readable}: {lhs}. How are you doing?", f"My {readable}: {rhs}.")
        elif talks % 3 == 1:
            lines = (f"We've spoken before. My {readable}: {lhs}.",
                     f"My {readable}: {rhs}. This is our recorded chat {talks + 1}.")
        elif talks % 3 == 2:
            lines = (f"Let's compare {readable}. I have {lhs}.", f"I have {rhs}.")
        else:
            lines = (f"Recorded earlier chats: {talks}. My {readable}: {lhs}.",
                     f"My {readable}: {rhs}.")
    else:
        lines = ((f"Hello, {right['label']}.", f"Hello, {left['label']}.") if not talks
                 else (f"Hello again, {right['label']}.", f"We've had {talks} recorded chat(s)."))
    # A neutral factual reference to a preceding interaction can be relevant
    # even on the first conversation. No hidden friendship or trust values.
    relevant = next((kind for kind in ("aid", "exchange", "combat", "recovery", "conversion")
                     if prior.get(kind)), None)
    if relevant and talks % 3 == 0:
        lines = ((f"My {readable}: {lhs}. Prior recorded {relevant}: {prior[relevant]}."
                  if field else f"Prior recorded {relevant}: {prior[relevant]}."), lines[1])
    return [{"speaker": p["id"], "label": p["label"], "text": line}
            for p, line in zip((left, right), lines)]


def activity_view(event, rule, kind, types, contact=None):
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
        dialogue = _dialogue(a, b, types, contact)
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
            "attribute": attribute, "detail": detail, "dialogue": dialogue,
            "contact": dict(contact or {})}
