# Architecture and behavior

The single-writer core is intentionally small. A fixed daily phase order is: weather/road events → work and food consumption → problem detection/quest issuance → quest assignment/resolution → annual demographic updates. The seeded Python PRNG is snapshotted completely. Identical initial world, Python runtime behavior, configuration, and intervention sequence produce identical canonical snapshot digests; cross-Python-version replay has not been verified.

Events are chronological and every causal parent is an earlier event ID. Quest opening references a real need; accept references opening; outcome references accept/open and any completed delivery or patrol event. The narrative interface walks ancestors up to a bounded depth/count rather than filling gaps with fabricated details.

## Economy and behavior model

Food is produced by farmers and consumed per resident per day. Weather modifies production; food is capped at a warehouse reserve; raids remove food; transfers conserve stock. Merchants add limited outside-trade income, creating currency intentionally. Children/new arrivals start with money. Quest rewards are reserved from settlement treasury, paid once on completion or refunded on closure. No fully closed accounting economy is claimed.

NPCs choose work/rest based on energy, jobs and age. Eligible guards, merchants and adventurers are scored by courage, skill, reputation, energy and proximity. Questing is virtual; travel time is abstracted. Relationships are small reciprocal affinity values, not a realistic social/romantic simulator. Memory stores the last 16 participating events. Demography uses annual birth/migration/death rules and a configured cap; role adaptation helps food crises. Scarcity cannot kill from starvation in v0.1, a deliberate stability simplification, not realistic demographics. In v0.2, rule packs tune the model; the default Balanced pack preserves the original behavior.

## Storage and boundaries

SQLite stores one complete, versioned JSON snapshot with SHA-256 checksum and revision. Transactions prevent partially written snapshots and stale writer overwrite. A checksum detects accidental corruption, not malicious tampering. Historical records are retained until safety limits; no compaction is implemented. Schema-1 saves are migrated in memory with the original Balanced rule settings. The explicit migrate command writes a separate schema-2 database and preserves the original. Checkpoint before long runs. A failed in-memory advance is not transactional; discard/reload on failure. Never load an untrusted database into a privileged process.

IPC is local stdin/stdout with a versioned request protocol. It is explicitly trusted host control (no remote auth, not safe to expose directly to game clients). The local report escapes JSON data and renders only text, with restrictive CSP. No external URLs, telemetry or service dependencies in the runtime.

## Extension boundaries

Use immutable, validated data-only rule packs, Python composition, tested core systems, and bounded JSONL observations. No executable mods or arbitrary dynamic plugin loading. The API is preview; stable extension contracts, event schema, migration, and SDKs are milestone work.

## Prompt-to-World compiler (v0.3)

Natural language → optional local Ollama structured draft or deterministic keyword draft → strict validation and constraint reconciliation → immutable Scenario → existing World. The planner is a separate module; it cannot call core interventions, execute model-supplied code or inject arbitrary event/quest history. Simulation and saves are unchanged; raw lore is separate plan metadata. Each draft is bounded and validated, and the user can export the scenario for exact replay. See [Prompt-to-World](PROMPT_TO_WORLD.md).

v0.4 adds a local loopback Studio adapter with a single lock governing generation publication, background ticks and observations. No GUI or wall clock enters the core. Optional scenario `trade_enabled` activates schema-3 route records (endpoints, trust, cumulative volume, last causal event), validated on restore. The deterministic weekly trade pass follows needs detection and precedes quest resolution. Disabled worlds omit the new scenario flag and route records to preserve schema-2 digests. The Studio map is a schematic projection, not a spatial simulation.

v0.5 adds opt-in deterministic geography (schema 4), with seeded grid/path reconstruction, bounded caravan escrow and expeditions, quest arrival gating and causal arrival events. The map projection shows daily resident positions and population-derived footprints. Existing schema 1–3 tick behavior is preserved. The core stays AI-free; Studio exposes bounded map state and tracking via the existing loopback API. See GEOGRAPHY.md for limits and phase ordering.

v0.6 adds opt-in Society state (schema 5). It derives motives from seed/agent ID, attaches bounded household and council records to existing causal events, alters rest/quest scoring and annual parent selection, then runs weekly/seasonal governance and monthly career/skill decisions after demography. Existing disabled worlds preserve identical RNG and snapshot representation. Studio and JSONL expose bounded society observations; see SOCIETY.md.

v0.7 adds schema 6, with a single persistent avatar overlay over the existing resident and optional geography, trade and society records. Avatar movement, commands, inventory and claims are deterministic and causal. The Studio host serializes and persists actions under its existing lock and compare-and-swap revision. Godot is a separate optional loopback client, not a simulation dependency. Old feature configurations omit the adventure flag and state, preserving their snapshot hashes.

v0.8 adds a read-only narrative adapter, not a new simulation phase. Quest root IDs and bounded causal ancestry link actual observed outcomes; NPC scope filters remembered and public events. The optional local model selects evidence indices and tone from a detached packet, with deterministic rendering and validated fallback. Model calls run outside the Studio lock and have no references to mutable world state. No save schema or canonical digest changes.

v0.8.1 custom scenarios extend the immutable Scenario with bounded challenge templates and optional settlement sector labels. Schema 7 stores these definitions with the existing quest/event records; no separate mutable incident database. The daily pass checks staggered triggers after ordinary need detection, records actual resident impacts and offers an escrow-backed quest. Generic resolution uses deterministic PRNG and stat effects. Old disabled scenarios omit the new fields and retain their digests.

v0.9 systems are an optional schema-8 overlay. Each settlement owns bounded resource stocks; daily job recipes use existing active workers, consume inputs, respect capacities, and produce outputs. Periodic faction levies conserve resources and objectives latch factual milestones. The native host is a separate single-writer journal service, with command replay, digest and CAS checks, periodic atomic compaction and validated SQLite backups. It retains the canonical core and snapshot format; CPU costs remain dominated by full snapshot digest generation. No wall clock or model enters core ticks.
