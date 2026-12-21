"""Immutable, data-only simulation rules. No executable mod loading."""
from dataclasses import asdict, dataclass, field, fields
import json
from pathlib import Path

MAX_RULE_BYTES = 32_000
MAX_FOOD = 1_000_000

def integer(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{label} must be an integer in [{lo}, {hi}]")
    return value

def label(value, field):
    if not isinstance(value, str) or not 1 <= len(value) <= 80 or not value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError(f"{field} must contain 1–80 printable characters")
    return value

def _bounds(obj, ranges):
    for key, lo, hi in ranges:
        integer(getattr(obj, key), lo, hi, key)

def _bool(value, name):
    if type(value) is not bool:
        raise ValueError(f"{name} must be boolean")

@dataclass(frozen=True, slots=True)
class ClimateRules:
    drought_min_days: int = 5
    drought_max_days: int = 15
    drought_yield_divisor: int = 5
    raid_min_threat: int = 30
    raid_max_threat: int = 69
    raid_loss_divisor: int = 5
    def __post_init__(self):
        _bounds(self, (("drought_min_days",1,60),("drought_max_days",1,60),
                       ("drought_yield_divisor",1,20),("raid_min_threat",1,100),
                       ("raid_max_threat",1,100),("raid_loss_divisor",1,100)))
        if self.drought_min_days > self.drought_max_days or self.raid_min_threat > self.raid_max_threat:
            raise ValueError("climate minimum exceeds maximum")

@dataclass(frozen=True, slots=True)
class EconomyRules:
    warehouse_days: int = 20
    farm_base_yield: int = 4
    farm_skill_divisor: int = 35
    merchant_income: int = 3
    fed_health_gain: int = 2
    hunger_damage: int = 5
    def __post_init__(self):
        _bounds(self, (("warehouse_days",5,80),("farm_base_yield",1,16),("farm_skill_divisor",5,100),
                       ("merchant_income",0,50),("fed_health_gain",0,20),("hunger_damage",0,30)))

@dataclass(frozen=True, slots=True)
class AgentRules:
    rest_threshold: int = 35
    rest_gain: int = 32
    work_energy_cost: int = 8
    quest_energy_cost: int = 5
    social_interval: int = 7
    affinity_gain: int = 5
    def __post_init__(self):
        _bounds(self, (("rest_threshold",1,99),("rest_gain",1,100),("work_energy_cost",1,100),
                       ("quest_energy_cost",0,100),("social_interval",1,365),("affinity_gain",0,100)))

@dataclass(frozen=True, slots=True)
class QuestRules:
    relief_enabled: bool = True
    patrol_enabled: bool = True
    relief_reward: int = 30
    patrol_reward: int = 20
    minimum_treasury: int = 8
    deadline_days: int = 10
    duration_days: int = 2
    retry_interval: int = 7
    shortage_days: int = 2
    recovery_days: int = 3
    donor_offer_days: int = 4
    donor_keep_days: int = 2
    convoy_days: int = 4
    assignment_health: int = 40
    assignment_energy: int = 35
    completion_health: int = 25
    distance_penalty: int = 25
    reputation_gain: int = 3
    patrol_difficulty: int = 55
    patrol_failure_damage: int = 15
    def __post_init__(self):
        _bool(self.relief_enabled,"relief_enabled"); _bool(self.patrol_enabled,"patrol_enabled")
        _bounds(self, (("relief_reward",1,500),("patrol_reward",1,500),("minimum_treasury",1,500),
            ("deadline_days",2,60),("duration_days",1,59),("retry_interval",1,90),
            ("shortage_days",1,20),("recovery_days",2,30),("donor_offer_days",2,40),
            ("donor_keep_days",1,30),("convoy_days",1,15),("assignment_health",1,100),
            ("assignment_energy",0,100),("completion_health",1,100),("distance_penalty",0,100),
            ("reputation_gain",0,100),("patrol_difficulty",0,150),("patrol_failure_damage",0,99)))
        if self.duration_days >= self.deadline_days:
            raise ValueError("quest duration must be shorter than deadline")
        if self.minimum_treasury > min(self.relief_reward,self.patrol_reward):
            raise ValueError("minimum treasury cannot exceed either reward")
        if self.recovery_days <= self.shortage_days or self.donor_keep_days >= self.donor_offer_days:
            raise ValueError("invalid shortage recovery or donor reserve thresholds")
        if self.completion_health > self.assignment_health:
            raise ValueError("completion health cannot exceed assignment health")

@dataclass(frozen=True, slots=True)
class DemographyRules:
    birth_divisor: int = 7
    migration_floor: int = 5
    adapt_professions: bool = True
    def __post_init__(self):
        _bounds(self, (("birth_divisor",3,100),("migration_floor",0,20)))
        _bool(self.adapt_professions,"adapt_professions")

@dataclass(frozen=True, slots=True)
class RulePack:
    """Rules are fixed at world creation and embedded in every snapshot."""
    name: str = "Balanced"
    climate: ClimateRules = field(default_factory=ClimateRules)
    economy: EconomyRules = field(default_factory=EconomyRules)
    agents: AgentRules = field(default_factory=AgentRules)
    quests: QuestRules = field(default_factory=QuestRules)
    demography: DemographyRules = field(default_factory=DemographyRules)
    def __post_init__(self):
        label(self.name,"rule pack name")
        for key, cls in _GROUPS.items():
            if type(getattr(self,key)) is not cls:
                raise ValueError(f"{key} requires a validated {cls.__name__}")
        if self.economy.warehouse_days <= max(self.quests.recovery_days,self.quests.donor_offer_days):
            raise ValueError("warehouse must exceed recovery and donor offer thresholds")
    def to_dict(self):
        return asdict(self)
    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw,dict) or set(raw)-({"name"}|set(_GROUPS)):
            raise ValueError("invalid rule pack fields")
        out = {}
        if "name" in raw: out["name"]=raw["name"]
        for key, group in _GROUPS.items():
            if key in raw:
                value = raw[key]
                names = {f.name for f in fields(group)}
                if not isinstance(value,dict) or set(value)-names:
                    raise ValueError(f"invalid {key} rule fields")
                out[key] = group(**value)
        return cls(**out)
    @classmethod
    def load(cls, path):
        with Path(path).open("rb") as f:
            raw=f.read(MAX_RULE_BYTES+1)
        if len(raw)>MAX_RULE_BYTES:
            raise ValueError("rule pack exceeds size limit")
        return cls.from_dict(json.loads(raw))

_GROUPS = {"climate":ClimateRules,"economy":EconomyRules,"agents":AgentRules,
           "quests":QuestRules,"demography":DemographyRules}
