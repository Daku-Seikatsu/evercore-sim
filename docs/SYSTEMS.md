# Declarative systems authoring (v0.9 preview)

A scenario may contain a `systems` object (schema 8). These are real mutable stockpiles and data-driven rules. The world simulation still contains original food/work/health/profession/quest systems; custom systems augment them rather than replacing the whole runtime.

- Resources: up to 12, unique IDs, title, initial stock per settlement, maximum capacity 1–1,000,000.
- Jobs: up to 12 recipes spread across the five core roles, title, base role, output resource/rate, optional input resource/cost. Working adult NPCs are split among recipes bound to their base role (equal allocation, with the remainder rotated by day), so they cannot work two recipes on the same day; recipes consume their configured input first, respect storage limits, and cannot generate output without the required input. Jobs are authored aliases/recipes over five core roles, not a fully arbitrary NPC profession state machine.
- Factions: up to eight disjoint static settlement groups, each with one seat. Optional levy periodically moves up to the specified number of units from member stockpiles to the seat; limited by source supply and destination capacity. Optional `reserve` protects stock below a configured floor; `aid` is the maximum amount the seat sends to each member below that floor during each levy interval, without pushing the seat below the floor. This is a bounded economic law and need-responsive faction behavior, not dynamic membership, diplomacy or a full political simulation.
- Objectives: up to eight named threshold milestones (one town, global sum, or every town individually). A comparison is `at_least` (default) or `at_most`; the latter allows zero as a threshold. `town: -1` targets every settlement, `town: 0` targets the global sum, and positive town IDs target one settlement. `metric` is `resource` (default), `population`, `treasury`, or `day`. Non-resource objectives must set `resource` to an empty string; day objectives use `town: 0`. Population and treasury are sampled during the systems pass (before demographic and society updates). `outcome` is `milestone` (default), `victory`, or `defeat`. The first achieved terminal objective latches the scenario outcome (authored order breaks same-day ties); simulation continues, and subsequent objectives can still complete. When met, an objective is latched and records a real event. This does not halt the simulation.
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

Python `World.get_systems()` returns detached definitions/state. `World.transfer_resource(source,target,resource,amount)` emits an event for a valid conserved transfer. JSONL `systems` and `transfer_resource` use corresponding fields. Native host exposes those through its versioned query/command routes. Full arbitrary professions, executable plugins, dynamic faction membership and diplomacy, automatic stop-on-outcome policy, and price discovery are future work.

## Example extended objectives and faction policy

```json
{"key":"union","title":"Union","seat":1,"members":[1,2],"levy_resource":"parts","levy":5,"interval":7,"reserve":40,"aid":8}
```

```json
{"key":"survive","title":"Survive 100 days","resource":"","metric":"day","threshold":100,"town":0,"outcome":"victory"}
```

In Studio, open Advanced scenario editor, then Open visual editor to edit settlements, resources, recipes, factions and objectives with labeled fields. The underlying JSON remains visible and editable; validate it before creating a fresh world. Removing referenced entities requires fixing their references, and validation rejects inconsistent scenarios. No live editing of an existing save.

## Optional v1.0 candidate policies

Set `systems.specialties: true` to assign each living adult a stable authored recipe key based on resident ID and base role. Workers still act through the five built-in behavioral roles; a role may have any of the bounded authored job labels, and specialty workers contribute only to their assigned recipe. The agent detail and page API report the specialty. Arbitrary executable NPC behavior is intentionally unsupported.

Set `systems.politics: true` (requires factions) to enable changing settlement affiliation. Seats cannot defect. Every 30 days, a non-seat lacking reserves may choose an alternative faction offering applicable surplus aid; decisions are deterministic and bounded. A trusted operator may issue `political_action` with command `{"op":"affiliate","town":2,"faction":"south"}` (empty faction means independent) or `{"op":"treaty","left":"north","right":"south","active":true}`. Treaties permit periodic reciprocal aid between compatible seats, conserving stocks. The membership and treaty state is reconstructed against transition events on restore; previous transitions and treaty aid have causal references. No warfare, unrestricted government scripting, or player-level political authority is promised.

Set `systems.stop_on_outcome: true` to stop at the end of the first terminal day. World.advance stops without moving further; persisted host commands after terminal state reject further advancement or mutation. Studio pauses. Existing worlds default to continued simulation and retain their prior canonical digests. All three flags are opt-in and editable via the visual scenario form or JSON.
