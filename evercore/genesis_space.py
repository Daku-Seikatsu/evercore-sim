"""Bounded, descriptive spatial telemetry, independent of save formats."""
from collections import Counter


def mobile_types(pack):
    """Types moved by authored effects, not guessed from labels or art."""
    return {r[e["side"]] for r in pack["rules"] for e in r["effects"]
            if e["op"] in ("approach", "wander", "disperse")}


class CrowdingTracker:
    """Sample day zero and end of each day; never mutate the world."""
    def __init__(self, pack):
        mobile = mobile_types(pack)
        self.rows = {t["id"]: {"mobile": t["id"] in mobile, "peak_same_cell": 0,
                               "max_streak": 0, "first_sustained_day": None}
                     for t in pack["types"]}
        self.streaks = dict.fromkeys(self.rows, 0)

    def sample(self, world, day):
        cells = Counter((e["type"], e["x"], e["y"]) for e in world.entities.values())
        population, peaks = Counter(), Counter()
        for (kind, _, _), count in cells.items():
            population[kind] += count
            peaks[kind] = max(peaks[kind], count)
        for kind, row in self.rows.items():
            peak = peaks[kind]
            row["peak_same_cell"] = max(row["peak_same_cell"], peak)
            crowded = row["mobile"] and peak >= 4 and 2 * peak >= population[kind]
            self.streaks[kind] = self.streaks[kind] + 1 if crowded else 0
            row["max_streak"] = max(row["max_streak"], self.streaks[kind])
            if self.streaks[kind] >= 3 and row["first_sustained_day"] is None:
                row["first_sustained_day"] = day

    def report(self):
        return {kind: dict(row) for kind, row in sorted(self.rows.items())}


def crowding_alerts(runs):
    """Warn when >=4 same-type mobile entities (>=50%) share a tile on
    >=3 consecutive samples. Deliberate gatherings are not failures."""
    alerts = []
    for kind in runs[0]["crowding"]:
        affected = [r for r in runs if r["crowding"][kind]["first_sustained_day"] is not None]
        if affected:
            alerts.append({"type": kind, "seeds": [r["seed"] for r in affected],
                           "peak_same_cell": max(r["crowding"][kind]["peak_same_cell"] for r in affected)})
    return alerts
