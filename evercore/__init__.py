"""A small, deterministic, game-engine-independent living world."""
from .engine import World
from .scenario import Scenario, TownSpec
from .storage import WorldStore
from .challenges import Challenge
from .systems import Systems,Resource,Job,Faction,Objective
from .rules import RulePack, ClimateRules, EconomyRules, AgentRules, QuestRules, DemographyRules

from .prompt_world import WorldPlan, plan_world

__version__ = "1.0.0rc1"
__all__ = ["WorldPlan", "plan_world", "World", "Scenario", "TownSpec", "Challenge", "Systems", "Resource", "Job", "Faction", "Objective", "WorldStore", "RulePack", "ClimateRules", "EconomyRules", "AgentRules", "QuestRules", "DemographyRules"]
