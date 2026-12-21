# Declarative systems authoring (v0.9 preview)

A scenario may contain a `systems` object (schema 8). These are real mutable stockpiles and data-driven rules. The world simulation still contains original food/work/health/profession/quest systems; custom systems augment them rather than replacing the whole runtime.

- Resources: up to 12, unique IDs, title, initial stock per settlement, maximum capacity 1–1,000,000.
- Jobs: up to 5 actual active recipes (one per base role), title, base role, output resource/rate, optional input resource/cost. Existing working adult NPCs contribute output; recipes consume their configured input first, respect storage limits, and cannot generate output without the required input. Jobs are authored aliases/recipes over five core roles, not a fully arbitrary NPC profession state machine.
- Factions: up to eight disjoint static settlement groups, each with one seat. Optional levy periodically moves up to the specified number of units from member stockpiles to the seat; limited by source supply and destination capacity. This is a conserved economic rule, not a full politics/law/diplomacy engine.
- Objectives: up to eight named resource threshold milestones (one town, global sum, or every town individually). A comparison is `at_least` (default) or `at_most`; the latter allows zero as a threshold. `town: -1` targets every settlement, `town: 0` targets the global sum, and positive town IDs target one settlement. When met, an objective is latched and records a real event. This does not halt the simulation.
- Host transfers conserve custom resources, reject invalid references, bounds and insufficient stock. No arbitrary expressions, scripts, network, dynamic plugins or eval.

## Create and edit

```sh
python -m evercore plan --backend offline --systems --prompt "Three orbital workshops with 90 residents" --scenario-out orbital.json
python -m evercore init orbital.db --scenario orbital.json
python -m evercore run orbital.db --days 30
python -m evercore systems orbital.db
```

See [orbital-workshops.json](../examples/scenarios/orbital-workshops.json). The optional local Ollama planner can draft the systems schema, with the same validation; missing systems use an offline profile when explicitly enabled. Defaults are finite profiles, not arbitrary semantic compilation. Studio's new-world editor loads an example, validates edited JSON and creates a fresh database; the current scenario can be exported. The Custom World Systems panel lists stockpiles and objective status. Existing saves are unaffected.

Schema example (in a scenario's systems field):

```json
{
  "resources": [
    {"key":"ore","title":"Ore","initial":50,"capacity":10000},
    {"key":"parts","title":"Parts","initial":0,"capacity":10000}
  ],
  "jobs":[
    {"key":"miner","title":"Miner","role":"farmer","output":"ore","rate":2,"input":"","cost":0},
    {"key":"maker","title":"Maker","role":"artisan","output":"parts","rate":1,"input":"ore","cost":2}
  ],
  "factions":[{"key":"union","title":"Union","seat":1,"members":[1,2],"levy_resource":"parts","levy":5,"interval":7}],
  "objectives":[{"key":"stockpile","title":"Build stockpile","resource":"parts","threshold":100,"town":0}]
}
```

Python `World.get_systems()` returns detached definitions/state. `World.transfer_resource(source,target,resource,amount)` emits an event for a valid conserved transfer. JSONL `systems` and `transfer_resource` use corresponding fields. Native host exposes those through its versioned query/command routes. Full general purpose arbitrary simulation language, user-authored executable plugins, dynamic factions, terminal victory rules and non-resource objective predicates, and per-resource market price discovery are future work.
