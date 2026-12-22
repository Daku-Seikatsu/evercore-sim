"""A small, deterministic, game-engine-independent living world."""
from .engine import World
from .scenario import Scenario, TownSpec
from .storage import WorldStore
from .challenges import Challenge
from .systems import Systems,Resource,Job,Faction,Objective
from .rules import RulePack, ClimateRules, EconomyRules, AgentRules, QuestRules, DemographyRules

from .prompt_world import WorldPlan, plan_world
from .genesis import GenesisWorld
from .genesis_store import GenesisStore

__version__ = "2.0.0"
__all__ = ["GenesisWorld", "GenesisStore", "WorldPlan", "plan_world", "World", "Scenario", "TownSpec", "Challenge", "Systems", "Resource", "Job", "Faction", "Objective", "WorldStore", "RulePack", "ClimateRules", "EconomyRules", "AgentRules", "QuestRules", "DemographyRules"]
