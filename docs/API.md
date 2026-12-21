# Quick integration

`World(Scenario.demo(), seed=42)` runs standalone. `World.advance(days)` accepts 0..36,500 days; `summary()`, `explain(event_id,limit=100)`, `chronicle(limit=10)`, `snapshot()`, `digest()` inspect state. `World.restore(snapshot)` validates records. Treat state collections as engine-owned; direct mutation can violate invariants. A trusted host may call `transfer_food(source_town_id,target_town_id,amount)` to intervene without minting resources.

Author scenarios by copying `examples/copper-vale.json`. 2–32 unique town names, 5+ NPCs each, max population at most 10,000, fertility 45–200, food reserve days 1–90, drought/raid rates 0–100 per thousand per day. Input files must be JSON under 128 KB. No scripts or evaluated expressions. Default calendar is 365 days per year; scenario supports 30–365.

## JSON Lines protocol (local only)

Launch `python -m evercore ipc copper.db` as a child process from a trusted game host. Send one UTF-8 JSON object per line (max 8192 bytes). Read one response line. Session changes are ephemeral; the database is not auto-saved. Use the Python API for persistent interventions.

```json
{"op":"status"}
{"op":"advance","days":30}
{"op":"events","after":0,"limit":50}
{"op":"explain","event":7}
{"op":"chronicle","limit":3}
{"op":"transfer_food","source":1,"target":2,"amount":10}
```

Responses contain `ok`, protocol `version` (1) and a `result` or error. `events` accepts an exclusive event ID cursor and limit 1–100. No arbitrary code or file paths in messages. `advance` limited to 365 days per command. Do not expose this adapter to public networks; authentication, per-world authorization, idempotency, quotas, encryption and authoritative gameplay validation are prerequisites for a service.

A future Godot/.NET/Unity integration can launch or connect to a trusted host process, read summaries and events, and map town IDs to scene entities. Roblox requires a separately authenticated network host or a Luau port, not this local IPC. No SDK has been shipped yet.
