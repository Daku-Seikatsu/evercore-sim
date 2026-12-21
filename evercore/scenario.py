"""Data-only world authoring. No dynamic imports or arbitrary code."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path

MAX_INPUT = 128_000
MAX_AGENTS = 10_000
ROLES = ("farmer", "merchant", "guard", "adventurer", "artisan")
def integer(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{label} must be an integer in [{lo}, {hi}]")
    return value

def label(value, field):
    if not isinstance(value, str) or not 1 <= len(value) <= 80 or not value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError(f"{field} must contain 1–80 printable characters")
    return value

@dataclass(frozen=True, slots=True)
class TownSpec:
    name: str
    population: int
    fertility: int = 100
    treasury: int = 1500
    food_days: int = 6

@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    towns: tuple[TownSpec, ...]
    max_population: int = 1000
    drought_chance: int = 18  # per 1000 per town per day
    raid_chance: int = 9
    days_per_year: int = 365
    def __post_init__(self):
        label(self.name, "world name")
        if not 2 <= len(self.towns) <= 32:
            raise ValueError("2–32 settlements required")
        if len({t.name for t in self.towns}) != len(self.towns):
            raise ValueError("settlement names must be unique")
        for town in self.towns:
            label(town.name, "settlement name")
            integer(town.population, 5, MAX_AGENTS, "population")
            integer(town.fertility, 45, 200, "fertility")
            integer(town.treasury, 0, 1_000_000, "treasury")
            integer(town.food_days, 1, 90, "food_days")
        integer(self.max_population, sum(t.population for t in self.towns), MAX_AGENTS, "max_population")
        integer(self.drought_chance, 0, 100, "drought_chance")
        integer(self.raid_chance, 0, 100, "raid_chance")
        integer(self.days_per_year, 30, 365, "days_per_year")
    def to_dict(self):
        return asdict(self)
    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw, dict) or not isinstance(raw.get("towns"), (list, tuple)):
            raise ValueError("scenario requires a towns array")
        try:
            return cls(**{**raw, "towns": tuple(TownSpec(**t) for t in raw["towns"])})
        except (TypeError, KeyError) as exc:
            raise ValueError("invalid scenario fields") from exc
    @classmethod
    def load(cls, path):
        with Path(path).open("rb") as f:
            data = f.read(MAX_INPUT + 1)
        if len(data) > MAX_INPUT:
            raise ValueError("scenario exceeds size limit")
        return cls.from_dict(json.loads(data))
    @classmethod
    def demo(cls):
        return cls("The Copper Vale", (TownSpec("Alderbridge", 28, 115),
            TownSpec("Saltmere", 22, 85), TownSpec("Highwatch", 20, 135)), max_population=150)
