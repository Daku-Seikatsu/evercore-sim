"""Serializable data; all state changes are owned by the simulation."""
from dataclasses import dataclass, field

@dataclass(slots=True)
class Agent:
    id: int
    name: str
    town: int
    role: str
    age: int
    health: int = 100
    energy: int = 100
    gold: int = 20
    courage: int = 50
    skill: int = 50
    reputation: int = 0
    alive: bool = True
    parents: tuple[int, ...] = ()
    memory: list[int] = field(default_factory=list)
    relations: dict[int, int] = field(default_factory=dict)
    action: str = "settle"

@dataclass(slots=True)
class Town:
    id: int
    name: str
    fertility: int
    food: int
    treasury: int
    drought: int = 0
    threat: int = 0
    weather_event: int = 0
    shortage_event: int = 0
    threat_event: int = 0

@dataclass(slots=True)
class Quest:
    id: int
    kind: str
    town: int
    cause: int
    reward: int
    created: int
    deadline: int
    opening: int
    status: str = "open"
    agent: int = 0
    donor: int = 0
    due: int = 0
    accepted: int = 0
    outcome: int = 0

@dataclass(frozen=True, slots=True)
class Event:
    id: int
    day: int
    kind: str
    town: int
    actors: tuple[int, ...]
    causes: tuple[int, ...]
    summary: str
    quest: int = 0
