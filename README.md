# EVERCORE

[![Tests](https://github.com/Daku-Seikatsu/evercore-sim/actions/workflows/test.yml/badge.svg)](https://github.com/Daku-Seikatsu/evercore-sim/actions/workflows/test.yml) · **v2.0.0 local release staging** · Apache-2.0
**Describe a world. Let it live.**

Evercore is an open-source, headless simulation toolkit for games and interactive fiction. Its residents pursue needs, settlements experience shortages and raids, agents take on quests, and the resulting history is recorded as a causal graph. Prompt-to-World uses a local language model to turn your description into a validated scenario. The simulation then runs independently, without any AI calls, API key, or runtime dependency beyond Python.

> **v1.0 scope: local simulation engine.** Unity and Unreal adapters and public hosting are experimental and outside the stable support contract. Do not expose the local host to the internet. This is not a finished RPG or a rendering engine.

## v1.0 — local simulation engine

This version adds opt-in dynamic faction affiliation, peaceful treaties, stable authored job specialties, terminal stopping, and a transport-independent world authorization boundary. The engine remains headless/local-first. Real Ollama 0.40.21 with Qwen3 4B passed the candidate acceptance smoke. Other models and platforms are not certified. See the [support contract and release criteria](docs/RELEASE_CANDIDATE.md).

## v0.9 — platform preview

EVERCORE can now host a persistent simulation for native game clients and author data-driven resources, recipes, factions, levies and objectives. The Studio includes a JSON scenario editor; use `--systems` for the CLI planner and see [Systems authoring](docs/SYSTEMS.md). The original snapshot mode remains supported. For an authenticated, versioned native integration API, use the optional journal host; see [Developer integration](docs/HOST.md). Python and Godot host clients are tested live. Unity and Unreal reference adapters still require engine-side compilation and acceptance.

## Platform features

The engine supports resource/population/treasury/day objectives, a latched scenario outcome, shared-role recipes, faction resource reserves and aid, visual scenario authoring and stronger loopback host permissions. These are bounded preview extensions, not a complete political simulation or hosted multiplayer service. See [integration acceptance](docs/INTEGRATION_ACCEPTANCE.md).

## Genesis — prompt-to-mechanics

Generate distinct entity types, rules and interacting mechanics in a separate bounded runtime. Launch with `python -m evercore genesis studio genesis.db`. The default built-in guided compiler needs no Ollama, model download, API key or network. Try World War VI, Zombie outbreak, Farming village or Crystal workshop; edit the expanded instructions to create original custom types and rules. Legacy offline presets remain available. Optional local Ollama interprets free-form descriptions. Inspect, validate, trial, tune, run and export packs. The Simulation Testing Lab compares multiple deterministic seeds before creating a world, reporting inactive mechanics, population trends and transfer-stock pressure. The experimental World Architect extracts editable requirement contracts, compiles and tests them across three seeds, and permits one bounded repair. The Genesis Studio offers an original isometric visualization or tactical grid, smoothly animated movement, and Living Agents for new packs: scheduled movement, evidence-driven fictional combat flashes, factual conversation bubbles and interaction history, plus optional Autonomous Minds with deterministic individual traits, authored movement decisions, persistent contact memories, optional Intelligent Navigation with authored blocked tiles, roads, reachable destinations and recorded route playback, and the selectable movement-only Living clock and original daily clock. See [Genesis](docs/GENESIS.md) for capabilities and limitations. The classic v1.0 engine and saves remain unchanged.

## Live World Studio — start here

Run the local browser-based studio from the repository (Python 3.11+):

```sh
python -m evercore studio myworld.db
```

Open the printed loopback URL (normally http://127.0.0.1:8765). For a new path, describe a world, choose the offline planner or a locally installed Ollama model, and generate. For an existing save, inspect it directly. Pause or run 1, 5, or 20 simulated days per second (actual speed depends on workload). Click settlements, NPCs, quests and events to inspect real state and causal history. Every advance saves to the same SQLite world. Keep the terminal running for autonomous time progression; closing the browser alone does not stop it.

New Studio worlds enable Living Adventures, Living Geography, Living Societies and faction trade by default. Pause time, inspect a resident and join using their ID. The yellow player marker travels through the shared world; buy equipment, explore landmarks, fight abstract road threats or claim local quests. Advance days to resolve journeys and requests, or leave the world running without joining. See [Living Adventures and Godot](docs/ADVENTURES.md). NPCs have seeded ambitions, form adult households, elect local stewards and adjust careers to needs. Inspect these in the Living Societies panel. Watch seeded terrain, NPC work locations, traveling caravans, quest journeys and landmark exploration. Zoom, pan or track an NPC. Existing saves retain their behavior; non-spatial worlds still show the schematic map. See [Living Societies](docs/SOCIETY.md), [Living Geography](docs/GEOGRAPHY.md) and [Live World Studio](docs/STUDIO.md).

### Scenario-specific mechanics (v0.8.1)

New prompts can now produce actual scenario-specific incident templates rather than always using a frontier survival loop. Offline profiles cover original dystopian, space, outbreak, campus, competition and urban settings. The local model can draft up to eight bounded custom incidents for other worlds; exported JSON is editable. Incidents affect real residents, create funded requests, resolve through skill/courage/social checks, and record causal outcomes. Background agriculture remains abstract; unrelated drought and road-raid requests are disabled for custom profiles unless explicitly requested. Existing databases retain their original scenario. Use a fresh database to try the new behavior. See [Scenario-specific mechanics](docs/CHALLENGES.md).

### Living Narratives (new in v0.8)

Every existing or newly generated world now supports read-only story arcs, NPC conversations and historical public reports. In Studio, refresh stories to see real quest attempts grouped by their causes; ask an NPC about their needs, local news, memories, relationships or discoveries. Choose the offline narrator (default), or explicitly enable local Ollama to select relevant evidence and tone. The model cannot change simulation state or supply unverified prose; the renderer uses actual recorded facts. See [Living Narratives](docs/NARRATIVES.md).

## Prompt-to-World — command line

Describe a fictional world in ordinary language. Evercore translates the description into validated settlements, NPC populations, weather and economic rules, then simulates their lives and causal quests.

**Use a local AI model** (Python 3.11+ and [Ollama](https://ollama.com/)). With Ollama running and a downloaded model:

```sh
ollama pull qwen3:4b
python -m evercore generate myworld.db --model qwen3:4b --prompt "Create five kingdoms with 2,000 inhabitants, food shortages, scarce magic and ancient ruins" --days 365
python -m evercore report myworld.db myworld.html
```

**Or try immediately without Ollama or internet:**

```sh
python -m evercore generate frontier.db --backend offline --prompt-file examples/prompts/five-kingdoms.txt --days 365
python -m evercore report frontier.db frontier.html
```

Open the HTML report locally. These commands create new files only; use fresh names when repeating them. The offline backend is a *limited keyword planner*, not a language model. The default backend is Ollama; only `--backend auto` explicitly allows a fallback. Use a downloaded local model and configure Ollama to disable cloud features if you require fully offline operation.

Preview without simulating anything, and optionally export reusable scenario JSON:

```sh
python -m evercore plan --backend offline --prompt "A peaceful region with 4 villages and 300 people" --scenario-out peaceful.json
python -m evercore init peaceful.db --scenario peaceful.json --seed 42
```

**Honest scope:** kingdoms are represented by settlements; magic, authored ruins, wars, custom detailed geography, full political systems and arbitrary game mechanics are currently lore or roadmap, not functional systems. The planner lists known unsupported concepts in `not_simulated`. Simulated quests still arise from actual events, not language-model fabrication. The generated plan is editable JSON; simulation is reproducible from the same validated scenario and seed, not necessarily from the same LLM prompt.

- [Prompt-to-World guide](docs/PROMPT_TO_WORLD.md)
- [Example prompts](examples/prompts/)
- [Generated example plan (offline)](examples/prompt-world-plan.json)
- [Pre-generated one-year Prompt-to-World inspector](examples/prompt-world-inspector.html) — download and open locally.
- [Pre-generated 100-year inspector](examples/world-inspector.html) — download and open locally.

**Why this matters:** the engine does not invent a quest title and then pretend it happened. A drought reduces food output; a shortage causes a funded relief request; an eligible NPC accepts; available supplies determine the outcome. Each event points to earlier facts.

## Use it as a library

```python
from evercore import plan_world, WorldStore

plan = plan_world("A peaceful valley, four villages and 300 people", backend="offline")
world = plan.create_world(365)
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
| Living Narratives: causal chains, grounded NPC dialogue, public reports, local evidence selection | Implemented locally |
| Living Societies: ambitions, households, elections, council budgets, careers | Implemented locally |
| Living Geography: terrain, pathfinding, travel, cargo escrow and exploration | Implemented locally |
| Live World Studio, time controls, schematic map, NPC/quest/causal inspectors | Implemented locally; no full accessibility certification |
| Optional one-faction-per-settlement, adjacent food trade and bilateral trust | Implemented locally |
| Prompt-to-World with optional local Ollama and offline fallback | Implemented; real Qwen3 4B smoke verified on Linux |
| Seeded NPCs, jobs, health, energy, courage, skills | Implemented |
| Settlement production, consumption, spoilage, drought and road danger | Implemented |
| Funded relief and patrol quests; claim, complete, fail, expire, cancel | Implemented |
| Bounded personal memories, reciprocal relationships, age, birth, death, parentage and migration | Implemented |
| Causal event graph and factual story arcs | Implemented |
| Atomic SQLite snapshots, stale-write detection, offline catch-up | Implemented |
| Python API, versioned local JSONL IPC, food-transfer intervention | Implemented |
| Offline searchable world inspector | Implemented |
| Validated declarative rule packs and host observation API | Implemented locally |
| SQLite backup and schema-1 migration | Implemented |
| Godot 4 reference client | Implemented (preview; live headless integration tested) |
| Unity and Unreal source adapters; public hosting | Experimental; not accepted for stable use |
| Roblox integration, multiplayer, full political systems and wars, full GOAP, 3D world, unconstrained LLM prose | Roadmap — not implemented |

## Architecture

```mermaid
flowchart LR
  Prompt[World description] --> Planner[Local Ollama or offline planner]
  Planner --> Validation[Validated scenario]
  Validation --> Core[Deterministic world]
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

The simulation owns authoritative facts; a future game host can render them. The bounded planner is outside the core: only validated scenario data enters canonical state, never executable model output or raw lore.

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
