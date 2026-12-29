"""Dependency-free guided-English compiler for original Genesis mechanics.

Every nonblank line is parsed or rejected. There is no model, network, code
execution, hidden genre substitution, or mutation of an existing save.
"""
import re

from .genesis import validate, MAX_TYPES, MAX_RULES
from .prompt_world import validate_prompt, PromptWorldError

# The same bounded identifiers and integer domains as the engine. Restrict
# numeric tokens before int conversion to keep parsing cheap even on bad input.
ID = r"[a-z][a-z0-9_]{0,23}"
INT = r"-?[0-9]{1,7}"
UINT = r"[0-9]{1,4}"
COMPARE = {"=": "eq", "!=": "ne", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}


class NativePromptError(ValueError):
    """Safe, fixed diagnostics. Never include untrusted source text."""


def _match(pattern, text, message):
    match = re.fullmatch(pattern, text, flags=re.ASCII)
    if match is None:
        raise NativePromptError(message)
    return match.groups()


def _effect(text):
    # Friendly aliases for conserving stock, and explicit participant roles
    # for all lower-level effects. Unused fields retain the exact pack schema.
    fields = {"side": "actor", "attr": "", "value": 0, "type": ""}
    match = re.fullmatch(rf"(take|give) ({UINT}) ({ID})", text)
    if match:
        verb, value, attr = match.groups()
        return {**fields, "op": "transfer", "side": "target" if verb == "take" else "actor",
                "attr": attr, "value": int(value)}
    match = re.fullmatch(rf"(add|set) (?:(actor|target) )?({ID}) ({INT})", text)
    if match:
        op, side, attr, value = match.groups()
        return {**fields, "op": op, "side": side or "actor", "attr": attr, "value": int(value)}
    match = re.fullmatch(rf"(become|convert|spawn) (?:(actor|target) )?({ID})", text)
    if match:
        op, side, kind = match.groups()
        return {**fields, "op": "convert" if op == "become" else op,
                "side": side or "actor", "type": kind}
    match = re.fullmatch(r"(approach|wander|disperse|remove|emit)(?: (actor|target))?", text)
    if match:
        op, side = match.groups()
        return {**fields, "op": op, "side": side or "actor"}
    raise NativePromptError("Invalid action; use take, give, add, set, become, convert, spawn, approach, wander, disperse, remove or emit")


def _rule(text, index):
    parts = [part.strip() for part in text.split("|")]
    if not 2 <= len(parts) <= 6:
        raise NativePromptError("Rule needs an actor and actions separated by |")
    actor, target, radius = _match(
        rf"({ID})(?: near ({ID}) within ({UINT}))?", parts[0],
        "Use Rule: actor near target within radius | action, or Rule: actor | action")
    actions = [p.strip() for p in parts[1].split(";")]
    if not 1 <= len(actions) <= 4:
        raise NativePromptError("Use one to four actions per rule")
    effects = [_effect(action) for action in actions]
    # Repeated movement at the same priority is mutually exclusive. Contact
    # actions default higher, so authored conversions happen before movement.
    moving = any(e["op"] in ("approach", "wander", "disperse") for e in effects)
    result = {"id": f"rule_{index:02d}", "label": f"{actor.replace('_', ' ')}: {effects[0]['op']}",
              "actor": actor, "target": target or "", "radius": int(radius or 0), "interval": 1,
              "chance": 1000, "priority": 40 if moving else 70, "conditions": [], "effects": effects}
    seen = set()
    for part in parts[2:]:
        key, _, arg = part.partition(" ")
        if key in seen:
            raise NativePromptError("Duplicate rule option")
        seen.add(key)
        if key in ("priority", "chance", "every"):
            value, = _match(rf"({UINT})", arg, "Rule option needs an integer")
            result["interval" if key == "every" else key] = int(value)
        elif key == "when":
            terms = arg.split(" and ")
            if not 1 <= len(terms) <= 8:
                raise NativePromptError("Use one to eight conditions joined by and")
            for term in terms:
                side, attr, cmp, value = _match(
                    rf"(actor|target)\.({ID})\s*(<=|>=|!=|=|<|>)\s*({INT})",
                    term.strip(), "Condition must look like actor.health <= 30")
                result["conditions"].append({"side": side, "attr": attr, "cmp": COMPARE[cmp], "value": int(value)})
        else:
            raise NativePromptError("Unknown rule option; use priority, chance, every or when")
    return result


def compile_native(prompt):
    """Compile guided English to validated data; unknown instructions fail closed."""
    try:
        source = validate_prompt(prompt)
    except PromptWorldError as exc:
        raise NativePromptError(str(exc)) from None
    # Exact shortcut names only. Long prose is never quietly treated as a preset.
    key = " ".join(source.lower().split())
    starter = STARTERS.get(key)
    if starter is not None:
        source = starter
    spec = {"schema": 1, "types": [], "groups": [], "rules": []}
    fields = {"world": "name", "map": "map", "capacity": "capacity"}
    seen = set()
    for line_no, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        keyword, sep, value = line.partition(":")
        keyword, value = keyword.strip().lower(), value.strip()
        try:
            if not sep or not value:
                raise NativePromptError("Use guided World:, Map:, Capacity:, Type:, Place:, Rule: lines or a named starter")
            if keyword in fields:
                if keyword in seen:
                    raise NativePromptError("Duplicate world setting")
                seen.add(keyword)
                if keyword == "world":
                    spec["name"] = value
                elif keyword == "map":
                    width, height = _match(rf"({UINT})\s*[xX]\s*({UINT})", value, "Map must look like 24x24")
                    spec.update(width=int(width), height=int(height))
                else:
                    cap, = _match(rf"({UINT})", value, "Capacity must be an integer")
                    spec["capacity"] = int(cap)
            elif keyword == "type":
                if len(spec["types"]) >= MAX_TYPES:
                    raise NativePromptError("Too many entity types")
                parts = [p.strip() for p in value.split("|")]
                if not 1 <= len(parts) <= 3:
                    raise NativePromptError("Use Type: id | label | attr=default[min..max]")
                kind, = _match(rf"({ID})", parts[0], "Type must use a lowercase identifier")
                attrs = []
                if len(parts) == 3:
                    pieces = parts[2].split(",")
                    if not 1 <= len(pieces) <= 12:
                        raise NativePromptError("Too many attributes")
                    for item in pieces:
                        attr, default, lo, hi = _match(rf"({ID})=({INT})\[({INT})\.\.({INT})\]", item.strip(),
                                                        "Attribute must look like stock=5[0..20]")
                        attrs.append({"id": attr, "default": int(default), "min": int(lo), "max": int(hi)})
                spec["types"].append({"id": kind, "label": parts[1] if len(parts) > 1 else kind.replace("_", " ").title(), "attributes": attrs})
            elif keyword == "place":
                if len(spec["groups"]) >= 32:
                    raise NativePromptError("Too many initial groups")
                count, kind, x, y, spread = _match(
                    rf"({UINT}) ({ID}) at ({UINT}),\s*({UINT})(?: spread ({UINT}))?", value,
                    "Place must look like 5 courier at 3,4 spread 2")
                spec["groups"].append({"type": kind, "count": int(count), "x": int(x), "y": int(y), "spread": int(spread or 0)})
            elif keyword == "rule":
                if len(spec["rules"]) >= MAX_RULES:
                    raise NativePromptError("Too many rules")
                spec["rules"].append(_rule(value, len(spec["rules"])+1))
            else:
                raise NativePromptError("Unknown instruction; use World, Map, Capacity, Type, Place, Rule")
        except NativePromptError as exc:
            raise NativePromptError(f"Line {line_no}: {exc}") from None
    if seen != set(fields):
        raise NativePromptError("World, Map and Capacity declarations are required")
    try:
        pack = validate(spec)
    except ValueError as exc:
        # Engine validation messages contain only fixed diagnostics from
        # validated fields; no source labels or model output are echoed.
        raise NativePromptError(f"Mechanics pack validation failed: {exc}") from None
    # Return the editable guided source, particularly useful for exact starters.
    return pack, source, starter is not None


WAR = """World: World War VI - The Last Nations
Map: 24x24
Capacity: 64
Type: aurora_soldier | Aurora soldier | supplies=8[0..20], health=80[0..100]
Type: ember_soldier | Ember soldier | supplies=8[0..20], health=80[0..100]
Type: civilian | Civilian | health=70[0..100]
Type: refugee | Refugee | health=55[0..100]
Type: medic | Medic
Type: supply_cache | Supply cache | supplies=65[0..100]
Type: shelter | Shelter
Place: 5 aurora_soldier at 7,8 spread 2
Place: 5 aurora_soldier at 7,15 spread 2
Place: 5 ember_soldier at 16,8 spread 2
Place: 5 ember_soldier at 16,15 spread 2
Place: 8 civilian at 10,9 spread 3
Place: 8 civilian at 13,15 spread 3
Place: 2 medic at 5,6 spread 2
Place: 2 medic at 18,17 spread 2
Place: 1 supply_cache at 8,6
Place: 1 supply_cache at 8,17
Place: 1 supply_cache at 15,6
Place: 1 supply_cache at 15,17
Place: 1 shelter at 4,5
Place: 1 shelter at 4,18
Place: 1 shelter at 19,5
Place: 1 shelter at 19,18
Rule: aurora_soldier near ember_soldier within 3 | add target health -8 | priority 100 | when actor.health > 35 and target.health > 0
Rule: ember_soldier near aurora_soldier within 3 | add target health -8 | priority 100 | when actor.health > 35 and target.health > 0
Rule: civilian near aurora_soldier within 2 | become refugee | priority 90
Rule: civilian near ember_soldier within 2 | become refugee | priority 90
Rule: aurora_soldier near supply_cache within 2 | take 4 supplies | priority 80 | when actor.supplies <= 12 and target.supplies >= 4
Rule: ember_soldier near supply_cache within 2 | take 4 supplies | priority 80 | when actor.supplies <= 12 and target.supplies >= 4
Rule: aurora_soldier near shelter within 2 | add health 8 | priority 75 | when actor.health < 90
Rule: ember_soldier near shelter within 2 | add health 8 | priority 75 | when actor.health < 90
Rule: aurora_soldier near shelter within 16 | approach | priority 60 | when actor.health <= 35
Rule: ember_soldier near shelter within 16 | approach | priority 60 | when actor.health <= 35
Rule: aurora_soldier near supply_cache within 16 | approach | priority 50 | when actor.supplies <= 5 and actor.health > 35 and target.supplies >= 4
Rule: ember_soldier near supply_cache within 16 | approach | priority 50 | when actor.supplies <= 5 and actor.health > 35 and target.supplies >= 4
Rule: aurora_soldier near ember_soldier within 16 | approach | priority 50 | when actor.supplies > 5 and actor.health > 35 and target.health > 0
Rule: ember_soldier near aurora_soldier within 16 | approach | priority 50 | when actor.supplies > 5 and actor.health > 35 and target.health > 0
Rule: civilian | wander | priority 40
Rule: refugee near shelter within 2 | disperse | priority 40
Rule: refugee near shelter within 16 | approach | priority 40
Rule: refugee near shelter within 2 | add health 5 | priority 70
Rule: medic near refugee within 2 | add target health 10 | priority 70 | when target.health < 100
Rule: medic near refugee within 16 | approach | priority 40 | when target.health < 80
Rule: refugee near refugee within 2 | emit | priority 30
Rule: civilian near civilian within 2 | emit | priority 30
Rule: aurora_soldier | add supplies -1 | priority 10
Rule: ember_soldier | add supplies -1 | priority 10
"""

CRYSTAL = """World: Lumen Exchange
Map: 12x12
Capacity: 12
Type: artisan | Artisan | charge=0[0..20]
Type: battery | Crystal battery | charge=20[0..20]
Type: beacon | Lantern beacon | charge=0[0..20]
Place: 1 artisan at 5,5
Place: 1 battery at 5,5
Place: 1 beacon at 5,5
Rule: artisan near battery within 0 | take 4 charge | priority 90
Rule: artisan near beacon within 0 | give 2 charge | priority 80
"""

ZOMBIE = """World: Last Light
Map: 24x24
Capacity: 64
Type: survivor | Survivor | supplies=6[0..20]
Type: infected | Infected civilian | progress=0[0..3]
Type: zombie | Zombie | health=80[0..80]
Type: supply_cache | Supply cache | supplies=60[0..100]
Type: shelter | Shelter
Place: 12 survivor at 6,6 spread 3
Place: 12 survivor at 17,17 spread 3
Place: 2 infected at 7,7 spread 1
Place: 4 zombie at 12,12 spread 2
Place: 1 supply_cache at 5,5
Place: 1 supply_cache at 18,18
Place: 1 shelter at 4,4
Place: 1 shelter at 19,19
Rule: zombie near survivor within 1 | become target infected | priority 100 | when actor.health > 0
Rule: survivor near zombie within 2 | add target health -6 | priority 85 | chance 400 | when target.health > 0
Rule: zombie | remove | priority 98 | when actor.health <= 0
Rule: survivor near survivor within 2 | emit | priority 70
Rule: infected | add progress 1 | priority 95
Rule: infected | become zombie | priority 90 | when actor.progress >= 3
Rule: survivor near supply_cache within 2 | take 4 supplies | priority 80 | when actor.supplies <= 12 and target.supplies >= 4
Rule: zombie near survivor within 16 | approach | priority 60 | when actor.health > 0
Rule: survivor near supply_cache within 16 | approach | priority 50 | when actor.supplies <= 4 and target.supplies >= 4
Rule: survivor | wander | priority 50
Rule: survivor | add supplies -1 | priority 10
"""

FARM = """World: Meadow Exchange
Map: 24x24
Capacity: 64
Type: farmer | Farmer | grain=0[0..12]
Type: field | Crop field | grain=12[0..24]
Type: market | Market stall | grain=0[0..40]
Type: resident | Resident | grain=0[0..8]
Place: 5 farmer at 6,6 spread 2
Place: 5 farmer at 17,17 spread 2
Place: 1 field at 4,4
Place: 1 field at 19,19
Place: 1 market at 8,8
Place: 1 market at 15,15
Place: 5 resident at 8,8 spread 2
Place: 5 resident at 15,15 spread 2
Rule: field | add grain 3 | priority 100
Rule: farmer near field within 2 | take 4 grain | priority 90 | when actor.grain <= 8 and target.grain >= 4
Rule: farmer near market within 2 | give 6 grain | priority 80 | when actor.grain >= 6 and target.grain <= 34
Rule: resident near market within 2 | take 2 grain | priority 70 | when actor.grain <= 4 and target.grain >= 2
Rule: farmer near market within 16 | approach | priority 50 | when actor.grain >= 6 and target.grain <= 34
Rule: farmer near field within 16 | approach | priority 50 | when actor.grain < 6 and target.grain >= 4
Rule: farmer | wander | priority 50
Rule: resident near market within 16 | approach | priority 40 | when actor.grain <= 4 and target.grain >= 2
Rule: resident | wander | priority 40
Rule: resident near resident within 2 | emit | priority 30
Rule: farmer near farmer within 2 | emit | priority 30
Rule: resident | add grain -1 | priority 10
"""

STARTERS = {
    "world war vi": WAR, "world war 6": WAR, "the last nations": WAR,
    "world war vi simulation": WAR, "world war 6 simulation": WAR,
    "create a world war vi simulation": WAR, "create a world war 6 simulation": WAR,
    "zombie outbreak": ZOMBIE, "zombie apocalypse": ZOMBIE,
    "farming village": FARM, "crystal workshop": CRYSTAL,
}
