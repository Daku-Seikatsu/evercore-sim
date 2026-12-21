"""A small, deterministic, game-engine-independent living world."""
from .engine import World
from .scenario import Scenario, TownSpec
from .storage import WorldStore
from .rules import RulePack, ClimateRules, EconomyRules, AgentRules, QuestRules, DemographyRules

__version__ = "0.2.0"
__all__ = ["World", "Scenario", "TownSpec", "WorldStore", "RulePack", "ClimateRules", "EconomyRules", "AgentRules", "QuestRules", "DemographyRules"]
