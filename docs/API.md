# Quick integration

`World(Scenario.demo(), seed=42)` runs standalone. `World.advance(days)` accepts 0..36,500 days; `summary()`, `explain(event_id,limit=100)`, `chronicle(limit=10)`, `snapshot()`, `digest()` inspect state. `World.restore(snapshot)` validates records. Treat state collections as engine-owned; direct mutation can violate invariants. A trusted host may call `transfer_food(source_town_id,target_town_id,amount)` to intervene without minting resources.

Author scenarios by copying `examples/copper-vale.json`. 2–32 unique town names, 5+ NPCs each, max population at most 10,000, fertility 45–200, food reserve days 1–90, drought/raid rates 0–100 per thousand per day. Input files must be JSON under 128 KB. No scripts or evaluated expressions. Default calendar is 365 days per year; scenario supports 30–365.

## Read-only observations

Use `World.query_agents(after=0,limit=50,town=None,role=None,alive=None)`, `query_quests(after=0,limit=50,town=None,status=None,kind=None)`, `query_events(after=0,limit=50,town=None,kind=None,quest=None)`. Each returns detached `items`, exclusive `next` cursor, and `exhausted`. Limit 1–100, scan at most 5,000 records per page; filtered pages may be empty while more data remains. Continue with the returned cursor, not with the number of items. `get_agent(id)` and `get_quest(id)` return a detached record. Read operations do not advance time or mutate state.

## Rule packs and saving

Use `RulePack.load(path)` and `dataclasses.replace(scenario,rules=pack)` before creating a world. See [RULE_PACKS.md](RULE_PACKS.md). A schema-1 snapshot loads in memory using Balanced defaults; the first ordinary save upgrades the persisted snapshot. For a safe separate copy use `WorldStore(source).migrate(destination)`. `backup(destination)` creates a consistent SQLite copy retaining the original revision and clock anchor. Neither operation overwrites a destination.

## JSON Lines protocol (local only)

Launch `python -m evercore ipc copper.db` as a child process from a trusted game host. Send one UTF-8 JSON object per line (max 8192 bytes). Read one response line. Session changes are ephemeral; the database is not auto-saved. Use the Python API for persistent interventions.

```json
{"op":"status"}
{"op":"advance","days":30}
{"op":"events","after":0,"limit":50}
{"op":"explain","event":7}
{"op":"chronicle","limit":3}
{"op":"transfer_food","source":1,"target":2,"amount":10}
{"op":"agents","town":1,"role":"farmer","alive":true,"after":0,"limit":20}
{"op":"quests","status":"completed","after":0,"limit":20}
{"op":"agent","id":1}
{"op":"quest","id":1}
{"op":"events","kind":"quest_completed","after":0,"limit":20}
{"op":"rules"}
```

Responses contain `ok`, protocol `version` (1) and a `result` or error. `events` accepts an exclusive event ID cursor and limit 1–100. For compatibility the events operation uses `events` rather than `items`. All observation pages include `next` and `exhausted`. No arbitrary code or file paths in messages. `advance` limited to 365 days per command. Do not expose this adapter to public networks; authentication, per-world authorization, idempotency, quotas, encryption and authoritative gameplay validation are prerequisites for a service.

A future Godot/.NET/Unity integration can launch or connect to a trusted host process, read summaries and events, and map town IDs to scene entities. Roblox requires a separately authenticated network host or a Luau port, not this local IPC. No SDK has been shipped yet.

## Living Adventures (v0.7)

Opt in with scenario `adventure_enabled=true` and `spatial_enabled=true` (CLI `--adventure` implies geography). Read `get_adventure()`; use explicit `adventure_action(command)` or JSONL operations `adventure` and `adventure_action`. Studio actions additionally require the current database revision. See [commands and Godot SDK](ADVENTURES.md).

## Living Narratives (v0.8)

Read-only narrative observations are available on all existing saves, without a schema change. `arcs`, `rumors`, `dialogue` and `narrate_arc` operations are deterministic offline via JSONL. Studio also offers optional asynchronous local evidence selection and captures the day/revision of each result. See [Narratives](NARRATIVES.md) for exact bounds, model modes and polling.

## Native host and systems (v0.9 preview)

Versioned native localhost REST-like endpoints are documented in [HOST.md](HOST.md), including revision-checked commands and SDK examples. [SYSTEMS.md](SYSTEMS.md) documents bounded custom stockpiles, recipes, faction levies and objectives. Schema 8 is used only when systems are enabled; previous snapshots continue unchanged. The v1 host wire identifier is a preview contract, not a stable 1.0 compatibility guarantee.
