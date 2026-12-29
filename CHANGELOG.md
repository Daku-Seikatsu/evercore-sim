# Changelog

## Unreleased

- Add opt-in Genesis schema 5 Intelligent Navigation: deterministic seeded editable terrain, impassable cells, road-first equal-length cardinal routing within authored approach range, reachable alternative destinations, blocked status, bounded route previews and observed-step animation. Keep schema 1–4 replay unchanged, preserve resource and non-movement semantics, and enforce separate navigation work limits for validation, advance, trial and lab.

- Add opt-in Genesis schema 4 Autonomous Minds: deterministic persistent personalities, staggered preference rhythms, individual priority-respecting movement goals, bounded real-event memories and contact affinity, and read-only per-entity profile inspection. Preserve authored non-movement effects and older save formats; validate snapshots and account for planning work within existing budgets.

- Refine Living Agents presentation with distinct type-colored fictional guard uniforms, event-based attack/reaction/gesture poses, non-overlapping bounded speech labels, shared within-cell display slots, and actual resource/aid interaction highlights. Diversify deterministic dialogue using recorded attributes and pair-specific retained contact counts, without modifying simulation rules or save formats.

- Add opt-in Genesis schema 3 Living Agents with bounded typed interactions and hourly schedules for simple fictional combat, aid, recovery and conversation; preserve daily stock transfers, conversions, production and mixed effects. Record participant evidence, validate restored interactions, animate only observed actions, and provide factual templated conversation history without Ollama. New built-in starter packs contain scenario-appropriate interaction and destination rules; old packs and saves retain their mechanics.

- Introduce opt-in Genesis schema 2 with a deterministic 24-hour clock, configurable bounded pure-movement schedules, daily hour overrides, hourly saves/replay, and Studio step/speed/time-of-day controls. Studio generations offer the living clock with fresh trial evidence; existing daily packs/saves and model acceptance retain their original format and semantics.
- Correct the animation browser smoke wait to use bounded direct evaluation under the unchanged strict CSP.

- Animate Genesis isometric entities between observed simulation positions with bounded, role-specific walking/shambling/robot/animal poses, direction, smooth retargeting, and reduced-motion controls. Cache terrain drawing; keep tactical and saved coordinates authoritative.

- Replace the fixed grass-and-crossroads illustration with seed-stable, scenario-specific procedural scenery and layouts, automatic or manually selected map themes, and visual-only geography. Existing world mechanics and saves remain unchanged.

- Add a default, dependency-free built-in guided prompt compiler with editable named starters (including World War VI), arbitrary declared types and supported effects, bounded execution trial, explicit errors and no model calls. Retain optional Ollama, legacy presets and existing saves.

- Clarify contact conversion ordering and participant semantics in model authoring; include bounded executable evidence in the real-model acceptance log without removing assertions.
- Render distinct procedural character and object silhouettes based on current type, label and movement; add visual-only session overrides for unusual generated types.

- Add scenario-independent crowding telemetry, opt-in bounded dispersal, a spatial contract check, and accurate map stack counts without changing existing saved mechanics.

- Fix Sunfield Commons market crowding with distributed stalls/fields, persistent delivery goals, bounded rest and resident shopping/home routines; show real recent entity activity. Preserve saved packs.
- Distinguish explicit initial entity counts from initial transfer-stock totals during model extraction; validate unambiguous count hints and retain typed initial stock evidence.

- Make World Architect extraction use discriminated, compact assertions with one bounded retry for malformed model output; keep strict canonical validation and all acceptance assertions unchanged.

- Add the development-preview World Architect: reviewable requirement extraction, three-seed executable contract evidence, one bounded repair, no fallback, and optional offline contract verification.
- Add original procedural isometric Genesis Studio map, selectable tactical grid and entity focus; presentation only, no saved-world schema changes.

- Add a read-only Genesis Simulation Testing Lab (CLI, Python and Studio): replay-check 2–8 seeds, track inactive/intermittent rules, state changes, all-entity population decline and transfer-stock pressure within the existing aggregate sandbox budget.

- Fix Genesis trial activity counts when a busy day exceeds retained history; AI pack validation now measures every emitted event without expanding the causal journal.

- Add the [Salt Meadows scenario](examples/salt-meadows.json) and [Short Granaries rule pack](examples/rules/short-granaries.json) to compare five days of food storage with the Balanced default of twenty.

## 2.0.0 — Genesis local engine (pending final acceptance)

- v1.1: general entity types, spatial groups, bounded integer attributes and validated data-only mechanics compiler.
- v1.2: prioritized behaviors, nearest-target interactions, conserved transfers, spawning, conversion, movement and causal events.
- v1.3: deterministic trial/replay, activity reporting, bounded single-rule probability tuning and SQLite recovery.
- v1.4: generic local Studio editor, map, entity and rule inspectors, portable example library and JSON import/export.
- v2.0 candidate: local Ollama compiler and standalone Genesis API/CLI; no arbitrary code or legacy host interoperability. Final real model/browser and platform acceptance required.


## 1.0.0 — local engine (pending release gate)

- Stable local contract for Python, scenario/save schemas 1–8 read compatibility, JSONL and authenticated loopback host API.
- Real Ollama 0.40.21 / Qwen3 4B candidate acceptance: two original scenarios, exact counts and continuation, grounded dialogue without mutation.
- Unity and Unreal adapters and public hosting remain experimental, outside the stable support contract.
- Adds the candidate features below; final tag requires green release-version CI and package/model/browser gates.

### Platform expansion

- Generalized stock objectives support upper bounds and all-settlement scope, preserving the v0.9 canonical representation for defaults.
- Population, treasury and elapsed-day objective metrics; first terminal outcome latch; optional faction levy reserves and need-based aid; multiple recipes per base role without double counting workers.
- Visual scenario form linked to validated JSON; native Unity/Unreal status and advance helpers (uncompiled); optional read-only host token and bounded request budget.
- Representative systems-enabled journal benchmark and browser smoke script, expanded regression and replay tests. CI validation required before merge.

## 0.9.0 — Platform preview

- Data-only custom resources, job recipes, factions and periodic resource levies, and latched stockpile objectives; optional prompt authoring, validated JSON editor and export.
- Schema 8 for custom systems, preserving schemas 1–7 and existing core digests.
- Incremental command journal, atomic checkpoint compaction, bounded recovery, validated backups and stale revision checks.
- Authenticated versioned localhost host with optional autonomous ticking and rolling per-process backup retention.
- Python and Godot native clients tested live; Unity reference component and Unreal plugin source scaffold (engine compilation not verified).
- Developer integration instructions, example authored scenario, reproducible journal benchmark and regression tests.

## 0.8.1 — Scenario relevance

- Data-only custom incident templates with schedule/condition triggers, targeted stat effects, funded quests, bounded approaches and causal outcome checks.
- Original offline dystopian, space, outbreak, campus, competition and urban profiles; optional structured local model authoring.
- Dystopian sector differentiation, asymmetric starting treasuries, competition-themed incidents; no recreation of an existing fictional setting.
- Unrelated default climate threats/quests disabled for custom prompts unless requested; inspect active mechanics in Studio.
- New custom worlds use schema 7; older worlds preserve their exact representation and behavior.

## 0.8.0 — Living Narratives preview

- Read-only quest arcs grouped by a shared initiating event, causal links between arcs, and recorded branching outcomes.
- NPC dialogue grounded in personal memories, home-settlement public reports, existing goals, relationships, requests and discoveries.
- Deterministic offline narration and optional local Ollama structured evidence/tone selection; no arbitrary generated prose, tools or canonical mutation.
- Studio narrative panel with source-event inspection and background model requests; CLI and JSONL narrative observations.
- Existing save schemas and simulation hashes are unchanged. No new runtime dependencies.

## 0.7.0 — Living Adventures preview

- Opt-in persistent resident avatar, local travel and landmark exploration, deterministic road encounters, inventory, equipment, ration purchases and reputation.
- Claim existing relief and patrol requests within a one-day competition window; the same escrow and NPC resolution rules apply.
- Schema 6 with validated avatar/journey records; older saves retain their exact behavior.
- Studio player controls and highlighted map marker; authenticated, revision-checked commands and JSONL actions.
- Original Godot 4 reference client, visual demo and live SDK smoke script. See [ADVENTURES.md](docs/ADVENTURES.md).

## 0.6.0 — Living Societies preview

- Seeded motivations and changing goals influence rest and quest assignment; relationship milestones and adult co-resident households with causal family births.
- Local steward elections, relief/security/development policies and finite treasury grants; dynamic professions and skill growth.
- Studio society panels, NPC family navigation, CLI and local JSONL social observations.
- Optional schema 5 retains earlier independent feature flags; existing schema 1–4 behavior preserved.

## 0.5.0 — Living Geography preview

- Opt-in seeded 48×32 terrain, forest, hills and river, weighted grid pathfinding and population-derived settlement footprints.
- Quest resolution requires travel; causal arrival events, exploration and landmark discovery, merchant caravans with food/payment escrow, arrival and return.
- Interactive terrain map with NPC markers, zoom, pan, tracking and cargo display.
- Schema 4 only for spatial worlds; schema 1–3 remain readable and legacy behavior remains unchanged.
- Studio generation uses the same offline/Ollama planner and explicit geography toggle; CLI `--spatial`.

## 0.4.0 — Live World Studio preview

- Local browser Studio: prompt creation via existing planner, persistent controls, schematic map, live events, paginated NPC/quest inspection, causal histories.
- Opt-in settlement factions, adjacent paid food trade, bounded trust, blockade and recovery; schema 3 only for trade-enabled worlds. Legacy saves and deterministic defaults remain schema 2.
- Loopback-only HTTP, origin/host/token validation, bounded requests, CSP and CAS save conflict handling.
- CLI `studio` and `--trade` for plan/generate; no new runtime dependencies.

## 0.3.0 — Prompt-to-World preview

- Describe a world using natural language and generate a validated scenario with a locally installed Ollama model.
- Strict structured-data schema, bounded loopback transport, model output validation, one retry, and explicit optional offline fallback.
- Deterministic offline keyword planner, exact supported population and settlement counts, rule preset selection, unsupported-mechanics disclosures.
- New `plan` and `generate` commands, scenario export, Python planning API, sample prompts and generated inspector.
- The deterministic simulation engine and save schema remain unchanged; no language model is needed after planning.

## 0.2.0 — rule packs, host observations and recovery

- Immutable data-only rule packs for climate, food economy, energy/social behavior, quest scheduling and demographics.
- Validated custom settings, Balanced defaults, Harsh Frontier and Peaceful Homestead examples.
- Save schema 2 supports schema-1 migration; genuine v0.1 fixture replayed to the same canonical state.
- Detached/paginated agent, quest and event observations and local JSONL client sample.
- Validated SQLite backups and non-destructive migrations, CLI inspection and scenario validation.
- Closed SQLite test connections explicitly to address first GitHub Windows CI failures.
- Tightened snapshot quest causality, assignment and outcome consistency checks.

## 0.1.0 — experimental preview

- Deterministic daily simulation, two causal quest lifecycles, economy, bounded memories and relationships, annual demography.
- SQLite snapshots with revision CAS and elapsed-time catch-up.
- CLI, local JSONL and validated host food transfer.
- Offline HTML world inspector, examples and automated tests.

## 1.0.0rc1 (development candidate)
- Opt-in dynamic faction affiliation and trusted treaty actions, stable custom recipe specialties, causal treaty assistance, and terminal stop policy.
- Dedicated-world gateway authorization with observer/player isolation and request budgets; optional loopback HTTPS reference with verified-certificate smoke.
- Expanded regression, Godot host, browser and actual legacy journal acceptance; candidate package/version and documented supported local API boundary. Final production readiness remains gated.
- Follow-up release hardening: reject hard-linked database aliases in scoped gateway configuration; preserve Studio keyboard focus and resident/travel selection across live refresh; accessible navigation, state and mobile controls; reject null/empty Unity reference requests.
- Extended browser acceptance checks and optional actual-Ollama smoke; engine runtime and independent deployment acceptance remain required.
- Align Studio loopback HTTP header and body framing validation with the native host: reject ambiguous duplicate authority/authentication, media type and length headers, any transfer encoding and incomplete bodies before dispatch.
