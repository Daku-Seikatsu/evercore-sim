"""Bounded, read-only multi-seed diagnostics for validated Genesis packs."""
from collections import Counter
import hashlib

from .genesis import GenesisWorld, MAX_WORK, canonical, number, validate, interaction_work
from .genesis_navigation import MAX_NAV_WORK,navigation_work
from .genesis_space import CrowdingTracker, crowding_alerts

MAX_LAB_SEEDS = 8
MAX_LAB_DAYS = 100
MAX_SEED = 2**63 - 1


def validate_lab(pack, seed, seeds, days):
    """Validate the entire experiment before allocating its first world."""
    pack = validate(pack)
    number(seeds, 2, MAX_LAB_SEEDS, "seed count")
    number(days, 1, MAX_LAB_DAYS, "lab days")
    number(seed, 0, MAX_SEED - seeds + 1, "first seed")
    # Match the single-trial sandbox ceiling across *all* selected seeds.
    targets = max(1, interaction_work(pack))
    if seeds * days * pack["capacity"]**2 * targets > MAX_WORK * 8:
        raise ValueError("Lab work budget exceeded; choose fewer seeds, days or smaller capacity")
    if seeds*days*navigation_work(pack)>MAX_NAV_WORK*16:
        raise ValueError("Lab navigation budget exceeded; choose fewer seeds or days")
    return pack


def _stock_fields(pack):
    """Only attributes explicitly used by a transfer are treated as stocks."""
    fields = {}
    definitions = {t["id"]: {a["id"]: a for a in t["attributes"]} for t in pack["types"]}
    for rule in pack["rules"]:
        for effect in rule["effects"]:
            if effect["op"] == "transfer":
                attr = effect["attr"]
                for kind in (rule["actor"], rule["target"]):
                    a = definitions[kind][attr]
                    fields.setdefault(attr, {})[kind] = (a["min"], a["max"])
    return {attr: dict(sorted(kinds.items())) for attr, kinds in sorted(fields.items())}


def _empty_stock():
    return {"holders": 0, "variable_holders": 0, "total": 0,
            "minimum_total": 0, "maximum_total": 0, "at_floor": 0, "at_ceiling": 0}


def _stocks(world, fields):
    # One scan of current entities; fixed-range attributes count toward stock
    # totals but not pressure flags. Missing types retain explicit zero rows.
    result = {attr: {kind: _empty_stock() for kind in kinds} for attr, kinds in fields.items()}
    by_type = {}
    for attr, kinds in fields.items():
        for kind, (lo, hi) in kinds.items():
            by_type.setdefault(kind, []).append((attr, lo, hi))
    for entity in world.entities.values():
        kind = entity["type"]
        for attr, lo, hi in by_type.get(kind, ()):
            row = result[attr][kind]
            value = entity["attrs"][attr]
            row["holders"] += 1
            row["total"] += value
            row["minimum_total"] += lo
            row["maximum_total"] += hi
            if lo < hi:
                row["variable_holders"] += 1
                row["at_floor"] += value == lo
                row["at_ceiling"] += value == hi
    return result


def _combined(rows):
    return {key: sum(row[key] for row in rows.values()) for key in _empty_stock()}


def _mark_pressure(records, snapshot, day):
    for attr, rows in snapshot.items():
        total = _combined(rows)
        n = total["variable_holders"]
        record = records[attr]
        for key, condition in (
            ("first_all_at_floor_day", n > 0 and total["at_floor"] == n),
            ("first_all_at_ceiling_day", n > 0 and total["at_ceiling"] == n),
            ("first_split_bounds_day", total["at_floor"] > 0 and total["at_ceiling"] > 0),
            ("first_no_holders_day", total["holders"] == 0),
        ):
            if condition and record[key] is None:
                record[key] = day


def _one_seed(pack, fields, seed, days):
    world = GenesisWorld(pack, seed)
    replay = GenesisWorld.restore(world.snapshot())
    spatial = CrowdingTracker(pack)
    spatial.sample(world, 0)
    initial = world.summary()
    start = initial["population"]
    min_population = peak_population = start
    min_day = 0
    half_day = extinction_day = None
    capacity_reached = start == pack["capacity"]
    active, changed = Counter(), Counter()
    type_population = {kind: {"initial": count, "minimum": count,
                              "first_half_day": None, "first_zero_day": None}
                       for kind, count in sorted(initial["counts"].items())}
    stock_initial = _stocks(world, fields)
    records = {attr: {"first_all_at_floor_day": None, "first_all_at_ceiling_day": None,
                       "first_split_bounds_day": None, "first_no_holders_day": None}
               for attr in fields}
    _mark_pressure(records, stock_initial, 0)
    stock_final = stock_initial
    final = initial
    for day in range(1, days + 1):
        final = world.advance()
        spatial.sample(world, day)
        other = replay.advance()
        activity = world.last_activity
        if final["digest"] != other["digest"] or activity != replay.last_activity:
            raise RuntimeError(f"Lab replay mismatch for seed {seed}, day {day}")
        active.update(activity["active_rules"])
        changed.update(activity["state_changes"])
        count = final["population"]
        if count < min_population:
            min_population, min_day = count, day
        peak_population = max(peak_population, count)
        if half_day is None and 2 * count <= start:
            half_day = day
        if extinction_day is None and count == 0:
            extinction_day = day
        for kind, record in type_population.items():
            current = final["counts"].get(kind, 0)
            record["minimum"] = min(record["minimum"], current)
            if record["first_half_day"] is None and 2 * current <= record["initial"]:
                record["first_half_day"] = day
            if record["first_zero_day"] is None and current == 0:
                record["first_zero_day"] = day
        capacity_reached |= count == pack["capacity"]
        stock_final = _stocks(world, fields)
        _mark_pressure(records, stock_final, day)

    for kind, record in type_population.items():
        record["final"] = final["counts"].get(kind, 0)
    stocks = []
    for attr, record in records.items():
        before, after = _combined(stock_initial[attr]), _combined(stock_final[attr])
        stocks.append({"attribute": attr, "initial": before, "final": after,
                       "net_change": after["total"] - before["total"],
                       "initial_by_type": stock_initial[attr], "final_by_type": stock_final[attr], **record})
    return {"seed": seed, "exact_replay": True, "initial_population": start,
            "final_population": final["population"], "minimum_population": min_population,
            "minimum_population_day": min_day, "peak_population": peak_population,
            "first_half_population_day": half_day, "first_extinction_day": extinction_day,
            "capacity_reached": capacity_reached, "initial_counts": initial["counts"],
            "final_counts": final["counts"],
            "type_population": type_population,
            "lost_initial_types": sorted(set(initial["counts"]) - set(final["counts"])),
            "active_rules": dict(active), "state_changes": dict(changed),
            "events": final["events"], "digest": final["digest"], "stocks": stocks,
            "crowding": spatial.report()}


def lab(pack, seed=42, seeds=3, days=10):
    """Evaluate consecutive deterministic seeds without changing or saving the pack.

    Report descriptive signals, not a balance/quality score. Entity counts
    include objects as well as NPCs. Transfer-stock totals can change through
    other authored mechanics, so a delta alone is not a conservation defect.
    """
    spec = validate_lab(pack, seed, seeds, days)
    fields = _stock_fields(spec)
    runs = [_one_seed(spec, fields, n, days) for n in range(seed, seed + seeds)]
    rule_coverage = []
    for rule in spec["rules"]:
        rid = rule["id"]
        rule_coverage.append({
            "rule": rid, "active_seeds": sum(rid in r["active_rules"] for r in runs),
            "changing_seeds": sum(rid in r["state_changes"] for r in runs),
            "events": sum(r["active_rules"].get(rid, 0) for r in runs),
            "state_changes": sum(r["state_changes"].get(rid, 0) for r in runs),
        })
    stocks = []
    for index, attr in enumerate(fields):
        records = [r["stocks"][index] for r in runs]
        stocks.append({
            "attribute": attr,
            "all_at_floor_seeds": sum(r["first_all_at_floor_day"] is not None for r in records),
            "all_at_ceiling_seeds": sum(r["first_all_at_ceiling_day"] is not None for r in records),
            "split_bounds_seeds": sum(r["first_split_bounds_day"] is not None for r in records),
            "no_holders_seeds": sum(r["first_no_holders_day"] is not None for r in records),
            "min_net_change": min(r["net_change"] for r in records),
            "max_net_change": max(r["net_change"] for r in records),
        })
    return {
        "name": spec["name"], "pack_digest": hashlib.sha256(canonical(spec).encode()).hexdigest(),
        "first_seed": seed, "seed_count": seeds, "days": days, "exact_replay": True,
        "summary": {
            "minimum_final_population": min(r["final_population"] for r in runs),
            "maximum_final_population": max(r["final_population"] for r in runs),
            "half_population_seeds": [r["seed"] for r in runs if r["first_half_population_day"] is not None],
            "extinction_seeds": [r["seed"] for r in runs if r["first_extinction_day"] is not None],
            "type_population_alerts": [
                {"type": kind,
                 "half_population_seeds": [r["seed"] for r in runs
                                           if r["type_population"].get(kind, {}).get("first_half_day") is not None],
                 "zero_population_seeds": [r["seed"] for r in runs
                                           if r["type_population"].get(kind, {}).get("first_zero_day") is not None]}
                for kind in sorted(runs[0]["type_population"])
                if any(r["type_population"].get(kind, {}).get("first_half_day") is not None for r in runs)
            ],
            "capacity_seeds": [r["seed"] for r in runs if r["capacity_reached"]],
            "crowding_alerts": crowding_alerts(runs),
            "no_state_change_seeds": [r["seed"] for r in runs if not r["state_changes"]],
            "inactive_rules": [r["rule"] for r in rule_coverage if r["active_seeds"] == 0],
            "intermittent_rules": [r["rule"] for r in rule_coverage if 0 < r["active_seeds"] < seeds],
            "events_without_changes_rules": [r["rule"] for r in rule_coverage
                                             if r["active_seeds"] and not r["changing_seeds"]],
        },
        "rule_coverage": rule_coverage, "stock_pressure": stocks, "runs": runs,
        "warning": "Population includes all entity types. Stock bounds, crowding, decline and inactivity are descriptive signals, not balance failures or quality scores.",
    }
