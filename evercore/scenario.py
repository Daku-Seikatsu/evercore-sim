"""Data-only world authoring. No dynamic imports or arbitrary code."""
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

MAX_INPUT = 128_000
MAX_AGENTS = 10_000
ROLES = ("farmer", "merchant", "guard", "adventurer", "artisan")
from .rules import RulePack, integer, label
from .challenges import Challenge,MAX_CHALLENGES,SECTORS
from .systems import Systems

@dataclass(frozen=True, slots=True)
class TownSpec:
    name: str
    population: int
    fertility: int = 100
    treasury: int = 1500
    food_days: int = 6
    sector: str = ""

@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    towns: tuple[TownSpec, ...]
    max_population: int = 1000
    drought_chance: int = 18  # per 1000 per town per day
    raid_chance: int = 9
    days_per_year: int = 365
    rules: RulePack = field(default_factory=RulePack)
    trade_enabled: bool = False
    spatial_enabled: bool = False
    society_enabled: bool = False
    adventure_enabled: bool = False
    challenges: tuple[Challenge,...] = ()
    systems: Systems | None = None
    def __post_init__(self):
        if not isinstance(self.challenges,tuple) or len(self.challenges)>MAX_CHALLENGES or any(type(c) is not Challenge for c in self.challenges) or len({c.key for c in self.challenges})!=len(self.challenges):
            raise ValueError("Invalid or duplicate scenario challenges")
        if self.systems is not None:
            if type(self.systems) is not Systems:raise ValueError("Invalid systems definition")
            self.systems.validate_towns(len(self.towns))
        if type(self.adventure_enabled) is not bool or (self.adventure_enabled and not self.spatial_enabled):
            raise ValueError("Living Adventures requires Living Geography")
        if type(self.trade_enabled) is not bool or type(self.spatial_enabled) is not bool or type(self.society_enabled) is not bool:
            raise ValueError('feature flags must be boolean')
        label(self.name, "world name")
        if not isinstance(self.rules,RulePack):
            raise ValueError("rules must be a validated RulePack")
        if not isinstance(self.towns,tuple) or any(type(t) is not TownSpec for t in self.towns):
            raise ValueError("towns must be a tuple of TownSpec")
        if not 2 <= len(self.towns) <= 32:
            raise ValueError("2–32 settlements required")
        if len({t.name for t in self.towns}) != len(self.towns):
            raise ValueError("settlement names must be unique")
        for town in self.towns:
            label(town.name, "settlement name")
            if town.sector not in ("",*SECTORS): raise ValueError("Invalid settlement sector")
            if town.sector and not self.challenges: raise ValueError("Settlement sector requires scenario challenges")
            integer(town.population, 5, MAX_AGENTS, "population")
            integer(town.fertility, 45, 200, "fertility")
            integer(town.treasury, 0, 1_000_000, "treasury")
            integer(town.food_days, 1, 90, "food_days")
        integer(self.max_population, sum(t.population for t in self.towns), MAX_AGENTS, "max_population")
        integer(self.drought_chance, 0, 100, "drought_chance")
        integer(self.raid_chance, 0, 100, "raid_chance")
        integer(self.days_per_year, 30, 365, "days_per_year")
    def to_dict(self):
        data=asdict(self)
        if not self.challenges: data.pop('challenges')
        if self.systems is None:data.pop('systems')
        else:data['systems']=self.systems.to_dict()
        for town in data['towns']:
            if not town['sector']: town.pop('sector')
        if not self.adventure_enabled: data.pop('adventure_enabled')
        if not self.society_enabled: data.pop('society_enabled')
        if not self.spatial_enabled: data.pop('spatial_enabled')
        if not self.trade_enabled: data.pop('trade_enabled')
        return data
    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw, dict) or not isinstance(raw.get("towns"), (list, tuple)):
            raise ValueError("scenario requires a towns array")
        challenges=raw.get("challenges",[])
        if not isinstance(challenges,(list,tuple)) or len(challenges)>MAX_CHALLENGES: raise ValueError("Invalid scenario challenges")
        try:
            return cls(**{**raw, "towns": tuple(TownSpec(**t) for t in raw["towns"]),
                          "challenges": tuple(Challenge(**c) for c in challenges),
                          "systems": Systems.from_dict(raw["systems"]) if raw.get("systems") is not None else None,
                          "rules": RulePack.from_dict(raw.get("rules",{}))})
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
