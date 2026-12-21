# EVERCORE

[![Tests](https://github.com/Daku-Seikatsu/evercore-sim/actions/workflows/test.yml/badge.svg)](https://github.com/Daku-Seikatsu/evercore-sim/actions/workflows/test.yml) · **v0.2.0 preview** · Apache-2.0
**Build worlds that live without players.**

Evercore is an early, open-source, headless simulation toolkit for games and interactive fiction. Its residents pursue needs, settlements experience shortages and raids, agents take on quests, and the resulting history is recorded as a causal graph. Everything runs locally without a language model, API key, or runtime dependency beyond Python.

> **v0.2.0 — experimental preview.** This is not a finished RPG, a rendering engine, or a production multiplayer server. API and save schema may change before v1.

## See a world evolve in under a minute

Requires Python 3.11+ (tested locally on 3.12). From this repository:

```sh
python -m evercore init copper.db --seed 42
python -m evercore run copper.db --days 365
python -m evercore chronicle copper.db --limit 3
python -m evercore report copper.db copper.html
```

Open `copper.html` in a browser to explore settlements, quests, and the exact event ancestry. No web server required. Use a new database/report filename when repeating these commands; creation never overwrites files.

[Pre-generated 100-year inspector](examples/world-inspector.html) — download/open the file locally.

**Why this matters:** the engine does not invent a quest title and then pretend it happened. A drought reduces food output; a shortage causes a funded relief request; an eligible NPC accepts; available supplies determine the outcome. Each event points to earlier facts.

## Use it as a library

```python
from evercore import World, WorldStore

world = World(seed=42)
world.advance(365)
for arc in world.chronicle(3):
    print(arc["title"])
    for event in arc["events"]:
        print(event["day"], event["summary"])

store = WorldStore("world.db")
store.create(world)  # new path only
```

Or install locally with `python -m pip install .` (build dependencies may require installation), then use the `evercore` command.

### Customize the simulation without changing code

```sh
python -m evercore validate-scenario examples/copper-vale.json --rules examples/rules/harsh-frontier.json
python -m evercore init frontier.db --scenario examples/copper-vale.json --rules examples/rules/harsh-frontier.json
python -m evercore run frontier.db --days 365
python -m evercore agents frontier.db --town 1 --role farmer --limit 5
python -m evercore quests frontier.db --status completed --limit 5
```

The default **Balanced** rules reproduce v0.1 behavior. **Harsh Frontier** and **Peaceful Homestead** are original, declarative examples with different weather, economy, NPC and quest behavior. Every rule pack is validated at creation and retained in the save. See [rule pack authoring](docs/RULE_PACKS.md).

Use `python -m evercore backup frontier.db frontier.backup.db` to create a validated, consistent SQLite backup. To upgrade a v0.1 world without touching the original: `python -m evercore migrate old.db upgraded.db`.

### Keep it alive when no one plays

- `python -m evercore watch copper.db --interval 60`: one simulated day every 60 seconds; commits each day while the process is running. Ctrl+C stops it.
- `python -m evercore catch-up copper.db --seconds-per-day 60 --max-days 365`: process elapsed time since the last save, capped per invocation. Remaining elapsed days are preserved for a later catch-up.
- `python -m evercore run copper.db --days 36500`: accelerate 100 default-calendar years.

Nothing runs while the host is switched off; catch-up computes elapsed events when restarted. A continuously hosted world requires a continuously running process.

### What actually works today

| Capability | Status |
|---|---|
| Seeded NPCs, jobs, health, energy, courage, skills | Implemented |
| Settlement production, consumption, spoilage, drought and road danger | Implemented |
| Funded relief and patrol quests; claim, complete, fail, expire, cancel | Implemented |
| Bounded personal memories, reciprocal relationships, age, birth, death, parentage and migration | Implemented |
| Causal event graph and factual story arcs | Implemented |
| Atomic SQLite snapshots, stale-write detection, offline catch-up | Implemented |
| Python API, versioned local JSONL IPC, food-transfer intervention | Implemented |
| Offline searchable world inspector | Implemented |
| Validated declarative rule packs and host observation API | Implemented (preview) |
| SQLite backup and schema-1 migration | Implemented |
| Godot/Unity/Roblox SDK, multiplayer, political factions and wars, full GOAP, 3D world, LLM prose | Roadmap — not implemented |

## Architecture

```mermaid
flowchart LR
  Host[Game host / CLI] --> API[Python API or local JSONL]
  API --> Core[Deterministic world]
  Core --> NPC[NPC choices]
  Core --> Economy[Settlement economy]
  NPC --> Quests[Quest lifecycle]
  Economy --> Quests
  Quests --> Events[Causal event history]
  Core --> Store[SQLite snapshot]
  Events --> Inspector[Offline world inspector]
```

The simulation owns authoritative facts; a future game host can render them. No prompts or language-model hallucinations enter the canonical state.

- [Scenario authoring](docs/API.md)
- [Rule pack authoring](docs/RULE_PACKS.md)
- [Host integration sample](examples/ipc_client.py)
- [Architecture and semantics](docs/ARCHITECTURE.md)
- [Research and upstream acknowledgements](docs/RESEARCH.md)
- [Roadmap and sponsorship plan](ROADMAP.md)
- [Security](SECURITY.md)
- [Contribution guide](CONTRIBUTING.md)

## Verification

```sh
python -m unittest discover -s tests -v
python -m tools.benchmark --days 36500
python -m tools.benchmark --agents 1000 --days 365
```

See [measured results](docs/QA.md) for the exact local environment and limitations. Performance figures are not guarantees on other machines.

## Support the work

Open issues with reproducible seeds, report incorrect causal chains, contribute examples and documentation, or help build integrations. The core remains available under Apache-2.0. A sponsorship program is planned; the maintainer must first complete GitHub Sponsors enrollment. No feature or response-time SLA is promised.

Evercore is an independently authored, AI-assisted project informed by prior open-source simulation research. No upstream code or game assets are bundled. See [RESEARCH.md](docs/RESEARCH.md) and [PROVENANCE.md](docs/PROVENANCE.md).

Licensed under [Apache-2.0](LICENSE). Project name is provisional pending naming and trademark review.
