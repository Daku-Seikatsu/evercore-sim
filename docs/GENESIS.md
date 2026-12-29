# Genesis — prompt-to-mechanics development candidate

Genesis is a separate data-only simulation runtime introduced alongside classic
Evercore. Existing v1.0 commands, save formats, journal host and Godot reference
clients remain unchanged; Genesis worlds do **not** use the classic world schema,
quest escrow, Unity/Unreal adapters or native host API. This is a bounded generic
simulation substrate, not arbitrary executable game generation.

## Start

```sh
python -m evercore genesis studio genesis.db
```

Open the printed loopback link. The default Built-in guided planner works
without any model: choose World War VI, Zombie outbreak, Farming village or
Crystal workshop, or author custom guided rules. Select Legacy offline examples
for the original zombie/farming presets, or Local Ollama for free-form fictional
descriptions. Generate, inspect/modify the pack, run a trial, then create the
world. Studio defaults to **Living Agents** for new packs (typed interactions
and movement schedules). Choose **Living clock** for movement-only hourly
schedules, or **Original daily clock** for the original format. Neither model-free mode interprets arbitrary natural-language prose.
The model may produce invalid or irrelevant drafts; validation and a short
simulation trial reject invalid or inert output, not every semantic error.
AI is used before world creation, never inside a tick.

## CLI and mechanics library

```sh
python -m evercore genesis library
python -m evercore genesis library apocalypse --out zombie.json
python -m evercore genesis validate zombie.json
python -m evercore genesis trial zombie.json --days 10
python -m evercore genesis lab zombie.json --seed 42 --seeds 3 --days 10
python -m evercore genesis balance zombie.json --rule zombie_contact --type zombie --target 20 --days 5 --out tuned.json
python -m evercore genesis create genesis.db tuned.json
python -m evercore genesis run genesis.db --days 5
python -m evercore genesis watch genesis.db --interval 1
python -m evercore genesis status genesis.db
python -m evercore genesis export genesis.db shared.json
python -m evercore genesis backup genesis.db genesis-backup.db
python -m evercore genesis plan --prompt "Crystal weavers transfer charge to lanterns" --backend ollama --out crystal.json
```

The library uses portable JSON rather than a registry or executable plugins.
Files are created exclusively; existing files are never overwritten. Studio
supports paste/import, full JSON export and visual editing of types, groups,
rules, attributes, conditions and effects, including adding/removing records.
Validate all references after modifications. A new world is required to apply
an edited pack; live migration of its schema is not supported.

## World Architect (development preview)

Use **Extract requirements** in the World Architect panel, inspect and edit
the JSON contract (including unsupported features), then select **Compile and
verify**. Select Local Ollama to reveal the architect; built-in and legacy offline
planner modes do not require it. The architect is explicitly local Ollama only. It never
silently substitutes a preset. The same workflow is available from the CLI:

```sh
python -m evercore genesis requirements --prompt "One courier collects ink from one depot" > contract.json
# Review/edit contract.json before compiling.
python -m evercore genesis architect --prompt "One courier collects ink from one depot" --contract contract.json --out ink.json
python -m evercore genesis verify-contract ink.json contract.json
```

The contract has `checks` (1–8) and `unsupported` (0–8 printable notes).
Each check has `id, description, kind, actor, target, op, side, attribute,
result_type, value`. Unused strings must be empty and unused numeric values
zero. Kinds:

- `initial_count`, `final_count`, `final_count_min`, `final_count_max`:
  compare the named actor type's count to value.
- `max_same_cell`: explicit maximum number of entities of a named type on one tile, sampled from day zero through day five in each seed.
- `active_effect`: observe at least one event (emit) or real state-changing
  action for a matching **single-effect** rule in every seed. Match actor,
  target, operation, side, attribute, result_type and amount exactly.
  Convert/spawn require result_type; add/set/transfer require attribute/amount.
- `stock_total`: for an explicitly transferred attribute, check initial
  and final aggregate totals both equal value. This is an endpoint check,
  not a proof of intermediate conservation under other rules.
- `initial_type_stock` / `final_type_stock`: check the initial or final transfer-stock total for a specified
  participating actor type.

Example (manual input, not dependent on a model):

```json
{"checks":[{"id":"courier_count","description":"One courier begins","kind":"initial_count","actor":"courier","target":"","op":"","side":"","attribute":"","result_type":"","value":1}],"unsupported":[]}
```

The local model extracts a compact contract with only fields relevant to each check;
unused fields are expanded to empty values for the reviewed JSON, and unexpected
fields are rejected rather than dropped. Invalid extraction may retry once, then
fails visibly without fallback. Narrow explicit initial-count declarations (e.g.
“Use exactly one depot and exactly one courier”) are checked against identified
entity types; stock quantities are separate assertions, never treated as headcounts.

The compiler attempts at most two complete drafts per reviewed contract, using
one compact evidence-based repair. Each attempt runs 3 consecutive independent
seeds for 5 days within the lab's existing aggregate budget; every seed must
experience a genuine state change, and every declared check must pass. Replay
mismatches fail closed; invalid drafts never become executable accepted packs.
Failed attempts are reported without leaking model responses; the CLI does not
write a pack on failure. Contract assertions are never changed to make a draft
pass. A passed contract is evidence only for those assertions and sampled
seeds, not proof of complete prompt fidelity; omitted/unsupported features need
human review. An unsupported note is not an executable assertion. A local
model may misinterpret descriptions, and model response time is independently
bounded per call (up to 300 seconds for CLI); no model runs during simulation.

### Built-in guided compiler (no external model)

Genesis Studio defaults to **Built-in guided**. This deterministic authoring
mode is Python-only: no Ollama installation, downloaded weights, API key,
network connection or additional dependency. Choose a starter, or enter
an exact short name (`World War VI`, `Zombie outbreak`, `Farming village`,
`Crystal workshop`). The named starter expands into editable guided text and
validates and executes a five-day deterministic replay trial. It is a named
starter, not AI interpretation of a longer free-form description.

Any original entity type, attribute and supported effect can be authored with
guided lines. For example, no model has to invent this charge-transfer world:

```text
World: Parcel exchange
Map: 12x12
Capacity: 12
Type: courier | Courier | parcels=0[0..20]
Type: depot | Depot | parcels=20[0..20]
Place: 1 courier at 5,5
Place: 1 depot at 5,5
Rule: courier near depot within 0 | take 2 parcels | priority 80
```

Use one declaration per line. World, Map and Capacity are required once.
Type uses a lowercase ID, optional label, and optional comma-separated
`attribute=default[min..max]` definitions. Place uses a count and coordinates
with optional `spread N`. Rules use `Rule: actor [near target within radius] |
actions [| options]` with up to four semicolon-separated actions:

- `take 2 stock` and `give 2 stock`: conserved transfer between actor and target.
- `add health 5`, `add target health 5`, `set health 100`: integer effects.
- `become refugee`, `become target infected`, `spawn request`: explicit type change/spawn.
- `approach`, `wander`, `disperse`, `remove`, `emit`: built-in movement/lifecycle operations.

Optional clauses use `| priority 80`, `| chance 500` (per thousand),
`| every 2` (days), and `| when actor.stock < 10 and target.stock > 0`.
Contact and other actions default to priority 70 and movement to 40; earlier
rules at a shared priority are tried first. All packs retain the same engine
validation, capacity, work and deterministic replay limits. Unknown lines fail
with a line number rather than silently dropping a request or selecting an
unrelated world. Native generation reports no state changes or sustained
crowding in its trial; the Testing Lab can run longer and multiple seeds.
Free-form natural language still requires optional local Ollama; the guided
compiler is not an unrestricted language model. The prior local Ollama and
legacy offline routes are retained. CLI plan now defaults to the built-in route;
specify `--backend ollama` to use model generation.

```sh
python -m evercore genesis plan --backend native --prompt "World War VI" --out war.json
python -m evercore genesis lab war.json --seeds 3 --days 20
python -m evercore genesis create war.db war.json
python -m evercore genesis studio war.db
```

Studio safely displays controlled compiler errors and allows up to five minutes
per attempt for the optional model. Existing worlds and saved mechanics are
unchanged.

### Isometric world view

The Studio map defaults to an original procedural isometric (2.5D) canvas
with scenario-specific shaded terrain, seeded paths/roads, scenery,
role-specific characters, crop plots and market canopies. Automatic map
themes use the immutable world name and entity type labels/identifiers.
Farming countryside, woodland, war-torn settlement, overgrown abandoned city,
urban district, desert, tundra, crystal valley and orbital colony have
different ground palettes, road layouts and original scenery. The initial
world seed and pack determine the layout, so the same world keeps its terrain
across reloads and simulation ticks; changing the seed or scenario changes
the layout. Trail worlds visually connect initial stationary landmark groups,
while urban worlds use seeded block patterns. The Map theme selector allows
manual visual overrides for unusual settings (browser session only). Real
entities are drawn from the simulation’s observed positions; decorative scenery is suppressed
on current and displayed occupied tiles for legibility. None of these visuals add
collision, movement costs, cover or resource sources to the engine. Survivors have rugged clothes and packs; fictional zombies
use an undead stance and palette, infected civilians wear visible markings,
and horde leaders have distinct silhouettes. Farmers, merchants, guards,
medics, workers, robots, fantasy adventurers, animals, vehicles, supply crates,
requests and crystals have distinct procedural artwork. Appearance is resolved
from the current type identifier, then its label, then movement rules for
unknown types. A converted entity therefore changes appearance immediately.
Unrecognized mobile entities get neutral silhouettes; unknown objects retain
neutral markers. If an unusual type is misclassified, open **Character and
object appearance** in the inspector, choose its type and an appearance, or
select Automatic to reset. Overrides are browser-session-only, never saved as
mechanics or sent to the server. Switch to Tactical grid for exact coordinates,
or select an entity and focus/zoom for detail. Entity positions are sourced
from the actual simulation, with tiny stable within-cell offsets to separate overlapping
markers. **Character motion** defaults to Smooth motion unless the browser
requests reduced motion. Existing entities tween from their last displayed
position to the latest observed tile over at most 760 ms, with directional
walking, undead shambles, robot strides, animal gaits and moving vehicles.
No movement is invented for stationary entities. If an observation arrives
mid-transition, the new transition begins from the displayed position; new
and removed IDs appear/disappear at the next observation, and converted IDs
use the current type immediately. Counts and the inspector always reflect
the actual latest snapshot, including when a crowd is still arriving.
The tactical grid and Instant positions mode show exact tiles without a
transition; the current animation can finish after pausing or stepping.
Animation stops when settled or the tab is hidden, and terrain drawing is
cached. Intermediate positions are visual estimates, not recorded routes,
physics, or additional decisions; skipped simulation days are not replayed
as movement history. Decorative terrain and paths do not affect movement, resources, or
simulation rules. This is not a full 3D renderer, imported game artwork,
navigation mesh, or graphical physics simulation. The entity inspector remains
the equivalent accessible state view.

### Sunfield Commons: autonomous village routines

The offline farming example now creates four neighborhood clusters with 20
farmers, 12 fields, four market stalls, eight residents and four homes. Farmers
harvest available grain, retain a food reserve, carry a persistent delivery
goal, deliver within two cells, rest when tired and explore when no work is
available. One movement priority makes travel alternatives exclusive; a
completed work action blocks travel that day. Residents collect market grain
and return home. Crop production, daily food consumption and outside surplus
sales are explicit events; each transfer conserves grain.

This is an authored data-only example, not universal collision avoidance or
an AI-generated economy. Real movement still uses grid cells; decorative
paths have no navigation effect. The inspector shows actual recent causal
events for a selected entity. Existing saves retain their original mechanics:
generate a fresh farming pack and use a new database to see the new routines.

## Living clock (format 2, development preview)

Select **Living clock** for new Studio generations to convert the
validated, original daily pack into schema 2 before its five-day trial.
No Ollama or new dependency is needed. On a previously imported daily pack,
click **Enable living clock on imported pack**, review the schedule in the
visual editor or JSON, and trial it again. The World Architect verifies its
original schema-1 draft; changing its clock changes the pack and invalidates
that evidence. Re-verify the modified pack through the CLI.

The clock is deterministic integer time: 24 simulated hours per day. Day is
elapsed full days starting at Day 0; hour is 00–23. A single hourly tick can
execute eligible, prioritized rules; a spawned or converted entity can act
in its new type on a subsequent tick. At normal playback speed Studio advances
one simulated hour per approximately one wall-clock second. **+1 hour** and
**+1 day** pause and step by 1 or 24 hours respectively. **1×, 2×, 5×, 10×**
execute 1, 2, 5 or 10 hourly ticks per server update; fast playback may skip
intermediate *visual* snapshots, never engine rules. The speed setting is
session-only. The chronicle and inspector indicate actual event hours.
Day/night coloring is presentation only, not a gameplay visibility system.

Schema 2 has all the original fields plus an explicit clock object, e.g.:

```json
{"movement":[{"rule":"walk_to_depot","hours":2,"start":6,"end":19}],
 "daily":[{"rule":"rest","hour":22}]}
```

- Every entry refers to one existing rule ID, without duplicates. Hours
  are integer 0–23, movement interval 1–24 hours; windows are inclusive and
  may wrap midnight (22–04). A movement rule is due at its window start and
  each interval within that window. Different movement rules can have
  different speeds or working hours; overnight schedules are explicit.
- Only pure `approach`, `wander` and/or `disperse` rules with original
  interval 1 can be accelerated. A rule combining movement with an attribute
  change, transfer, conversion, spawn, removal or emission **remains daily**.
  By default the upgrader schedules eligible pure movements every two hours,
  all day. It does not generate new behaviors automatically. If a mixed
  rule needs an hourly path, author a separate pure movement rule after
  reviewing the semantics.
- Daily rules keep their original interval and run at 00:00 unless an
  explicit daily hour is specified. An hour greater than zero belongs to the
  day ending at the next midnight. Thus each daily rule is evaluated at most
  once in each eligible calendar day, even if the clock advances quickly.
  Daily rules still obey authored conditions/chance/priority; a faster path
  can change when participants meet and which actions are eligible.
- The original work ceiling now accounts for worst-case repeated movement
  scans and repeated solo schedules, including aggregate trial/lab budgets.
  Oversized clock conversions fail visibly rather than silently skipping
  rules. Event history remains the same bounded chronological causal journal.
- Schema-1 packs and `evercore-genesis-1` saves remain byte-exact in replay
  and keep their once-per-day clock. The schema-2 clock and event timestamps
  use the separate `evercore-genesis-2` save format, including mid-day save,
  reload and backup. No automatic migration of immutable worlds is attempted.

CLI/API:

```sh
python -m evercore genesis plan --prompt "Zombie outbreak" --backend native --out daily.json
python -m evercore genesis living-clock daily.json --hours 2 --out living.json
python -m evercore genesis trial living.json --days 5
python -m evercore genesis create living.db living.json
python -m evercore genesis run living.db --hours 1
python -m evercore genesis watch living.db --hourly --interval 1
python -m evercore genesis studio living.db
```

Python: `GenesisWorld.advance_hours(n)` advances a schema-2 or schema-3 world by `n`
integer hours; `advance(days)` still advances complete 24-hour durations.
Clock conversion always creates a new reviewed pack: existing saves may be
exported into a new pack and new database, not modified in place.

The feature is not a minute-by-minute physics or pathfinding system. It
does not automatically invent sleeping, trading trips, vehicle acceleration
or work hours; schedules and rules define those mechanics. Cadence is
per rule, not a globally hardcoded scenario or role.

## Living Agents (format 3, development preview)

New Studio worlds default to Living Agents. The built-in guided compiler
does not need Ollama or any other service. Choose a starter, generate, inspect
the rules, run the trial or multi-seed lab, then create a **new** database.
Run at 1× or use **+1 hour** to inspect individual interactions. You can
also import a schema-1 or schema-2 pack and click **Enable Living Agents on
imported pack**; this opt-in invalidates any earlier timing/contract evidence.
No existing save is upgraded implicitly.

Schema 3 extends the schema-2 clock with a bounded `activities` list:

```json
[{"rule":"hit","kind":"combat","hours":4,"start":1,"end":23},
 {"rule":"talk","kind":"conversation","hours":4,"start":2,"end":23},
 {"rule":"trade","kind":"exchange","hours":0,"start":0,"end":23}]
```

Each record must match an existing single-effect rule, not its name.
A negative targeted health change is abstract combat; a positive targeted
health change is aid, a positive actor health change is recovery, a
targeted emit is conversation, a conserved transfer is exchange, a real
type change is conversion, and a positive solo attribute addition is
production. Effects with multiple operations are not tagged or accelerated.
Single-effect combat, aid, recovery and conversation with interval 1 may
use hourly schedules; the upgrader sets four-hour intervals at respectively
01:00, 03:00, 03:00 and 02:00 with repeated intervals until 23:00.
Movement remains every two hours by default, preserves authored schema-2
schedules on upgrade, and all other effects retain daily cadence. Hours
0 means use the original daily cadence or its existing daily hour override.
Rule conditions, chance, priority, range, bounded workloads and one-action-per-priority
scheduling continue to apply. Tags do not create missing interactions.

The isometric map shows a stylized fictional impact flash and measured
health change, visual transfer, recovery or conversion pulses, and paired
conversation bubbles at recorded participant positions. Guards use their
entity type's existing legend color plus abstract uniform markings, not
a shared identical uniform. An active recorded event drives a brief
attack, reaction, speech, transfer or work gesture on its participants;
stationary objects highlight during actual exchanges, aid or production.
Visible occupants of a cell use shared display slots, with objects
prioritized at the centre and exact total population badges for crowded
cells. This improves visual separation but does not change physical
movement, permit clipping-free rendering at arbitrary density, or add
engine collision rules. Grouped impact labels sum only the currently displayed
recorded hits and show their count; full individual events remain in the
chronicle. Recent interactions
and the entity inspector expose full dialogue and measured effects, including
with reduced motion enabled. Conversations are deterministic two-line
templates using shared recorded attributes (or greetings) and counts of
earlier pair-specific contacts in the retained journal. Repeated contacts
rotate shared attribute topics and phrasing; prior trade, aid or conflict
can be mentioned factually. The inspector and recent interaction list
show these measured contact counts. Memory is derived on observation,
bounded by the existing retained event window, and is not a persistent
relationship, sentiment or trust simulation. It uses no language model,
does not modify relationships or invent events. Only newly observed activity is animated; fast playback can
omit intermediate cues, while the chronicle retains its bounded record.
Schema-3 saves include pre-action participant evidence for tagged events
and use `evercore-genesis-3`. Restore validates references, ranges,
conditions and effect evidence; observations expose only bounded views, not
raw participant snapshots.

The World War VI starter includes reciprocal abstract health interactions,
retreat/recovery, aid, and social contact. Zombie outbreak includes contact
conversion, survivor defense, and social contact. Farming village includes
work, transfer, travel and conversation. Crystal workshop conserves its
authored charge through real transfers. Arbitrary guided worlds use the same
generic rules, not a hidden scenario-specific execution engine. Health
reaching zero does not automatically kill or convert an entity: author
those rules if needed. Flashes are fictional visual feedback, not a
ballistics, physics, terrain navigation or tactical AI system.

```sh
python -m evercore genesis living-agents daily.json --hours 2 --out agents.json
python -m evercore genesis lab agents.json --seed 42 --seeds 3 --days 10
python -m evercore genesis create agents.db agents.json
python -m evercore genesis studio agents.db
```

## Autonomous Minds (format 4, development preview)

Choose **Autonomous Minds** in Studio's simulation clock selector when
generating a new pack, or use **Enable Autonomous Minds** on a reviewed
schema-1–3 pack. This creates schema 4, keeping the Living Agents schedules
and adding an explicit allowlist, for example:

```json
{"minds":{"types":["farmer","resident"]}}
```

Automatic selection chooses authored movement, contact, conversion or
emitting actors, with an actor fallback for worlds without those rules.
It does not select ordinary static stock holders solely because they
receive resources. Review the allowlist in the visual editor.
The feature uses no Ollama, network or arbitrary executable code.

Each controlled entity has four integer personality traits (curiosity,
sociability, caution, diligence) and a staggered shift generated from the
seed and entity ID. Its 24-hour rhythm progresses through rest, work,
social and explore preference phases. These phases influence movement
choice but do not impose literal sleep, jobs, needs or time skips.
At each due movement tick the agent selects at most one eligible
actor-only movement rule. Authored priorities are authoritative; individual
traits, rhythm, destination continuity, affinity and deterministic
tie-breaking resolve competing eligible routes or equally near targets.
For recorded conversation rules, controlled actors also resolve equally near
partners using individual ties and affinity, without changing conversation
frequency. Rules still enforce original conditions, chance and radius. An arriving
agent may stay at its destination; if an earlier rule invalidates a planned
target or condition, the decision reports blocked instead of fabricating
a move. Mixed effects, transfers, combat, production, conversions and other
non-movement effects are never suppressed by the mind planner; the
original scheduling and per-priority semantics still apply to them.
Actor-only pure movement may have several authored movement effects in
one selected rule. The dotted selected-goal indicator is a destination
reference, not a navigation path.

Every actual tagged interaction updates a bounded personal memory of up to
eight events. For two controlled entities, real conversation and exchange
increase affinity by 1, aid by 2, and fictional combat decreases it by 3;
scores clamp to -100…100, contact counts cap at 255, and at most eight
relationships are retained by recency. A profile is independent of the
general retained event journal and survives save/reload. Affinity is a
transparent interaction score, not a claim about emotions or dialogue
intelligence. New entities get deterministic traits; conversions between
controlled types preserve identity and memories but reset the movement
goal. Removed or uncontrolled entities no longer have an active mind.
Existing stocks and attributes are the authoritative inventory, never
duplicated into a second balance.

Inspect a character for its traits, current preference phase, last movement
decision, actual attributes, relationships and memories. The main state API
returns lightweight mind summaries; selected profiles are fetched individually
with revision checks. Schema 4 saves use `evercore-genesis-4`, validate
ownership, deterministic traits, record limits and retained event
references, and roll back mind state with failed batches. Older schema 1–3
packs and save digests are unchanged. Upgrade/export into a fresh world,
not an in-place save migration. The planner has no free-form goal
invention, full pathfinding, physical collision avoidance, or hidden
autonomous economy. New behaviors still require authored executable rules.

```sh
python -m evercore genesis autonomous-minds agents.json --out minds.json
python -m evercore genesis lab minds.json --seed 42 --seeds 3 --days 10
python -m evercore genesis create minds.db minds.json
python -m evercore genesis mind minds.db 1
python -m evercore genesis studio minds.db
```

## Intelligent Navigation (schema 5, opt-in)

Choose **Intelligent Navigation (routed terrain)** in the Studio simulation clock
before generating a new world, or import a schema 1–4 pack and choose
**Enable Intelligent Navigation**. This creates a new schema 5 pack with
Autonomous Minds and an explicit, seed-stable terrain map:

```json
{"terrain":{"blocked":[[3,2],[3,3],[3,4]],"roads":[[1,3],[2,3]]}}
```

The default layout connects initial group anchors with bounded road cells and
places isolated interior obstacles using the specified terrain seed and world
name. It reserves every possible initial group spawn coordinate, including
spread. The same input produces the same terrain; changing the seed can produce
a different layout. The visual editor allows editing both coordinate arrays.
There are at most 512 blocked and 512 road cells. Coordinates must be integer,
in bounds, unique, and cannot overlap; blocked cells cannot intersect the
initial group spawn regions. Tiny or dense worlds may have few or no generated
obstacles. Authored obstacle walls may disconnect regions deliberately.

* A breadth-first cardinal search selects the shortest traversable path within
  the **authored approach radius** (now route length for controlled approach
  target selection, not just Manhattan distance). Road cells break equal-length
  search ties; they do not make movement faster.
* Controlled agents consider reachable eligible targets before applying their
  existing continuity, relationship and priority rules. A physically closer
  but unreachable target does not prevent selecting another reachable target.
  If no reachable approach or other eligible movement exists, the goal is
  recorded as blocked. A route longer than the authored radius is unavailable,
  even if a longer detour would exist.
* Each approach effect moves at most one cardinal tile. Wander and disperse
  cannot enter blocked cells; mixed and uncontrolled movement effects also
  obey terrain, without suppressing their non-movement effects. Multiple
  authored effects may still move more than once per tick.
* Spawn, conversion, transfers and other authored effects retain their
  existing semantics. Entities can share an open cell: there is no dynamic
  collision avoidance, line of sight, projectile blocking, building interior,
  road speed bonus, or automatic connection of every authored region.
* The selected mind inspector shows a read-only route to its last chosen,
  still-eligible destination based on **current** positions, not a guaranteed
  future plan. The isometric and tactical maps show actual blocked cells and
  roads independently of their decorative theme. A dashed route uses the
  engine-provided coordinates. Playback animates contiguous adjacent
  movement evidence from the last 60 events; if evidence is incomplete or a
  multi-effect change lacks intermediate steps, the actual position is shown
  rather than inventing a shortcut through an obstacle.
* The separate navigation budget bounds daily grid-cell visits (each has at
  most four neighbors), and limits batch, trial and multi-seed lab work.
  Searches stay within radius 0–16, use deterministic neighbor ordering, and
  run without a model or network. Schema 5 saves use `evercore-genesis-5`;
  all stored entity/event coordinates must be passable. Schemas 1–4 retain
  their original behavior and digest. No in-place save migration.

```sh
python -m evercore genesis navigation minds.json --seed 42 --out routed.json
python -m evercore genesis validate routed.json
python -m evercore genesis lab routed.json --seed 42 --seeds 3 --days 10
python -m evercore genesis create routed.db routed.json --seed 42
python -m evercore genesis studio routed.db
```

## Mechanics language (format 1)

Root object: schema=1, name, width/height (2–64), capacity (1–1024), types,
groups, rules. Identifiers are 1–24 lower-case ASCII letters/digits/underscores
starting with a letter. Type entries contain id, label and array of attributes
(id, min, max, default); all attribute values are bounded integers.
Initial group entries contain type, count, x, y, spread (seeded displacement).

Rules have id, label, actor type, target type (empty for solo), radius (Manhattan),
interval (days), chance (per thousand), priority, conditions and effects.
Conditions compare an actor or target attribute to an integer using eq/ne/lt/le/gt/ge.
Target selection is closest matching other entity, ties resolved by lowest ID.
Rules run in descending priority then ID order. One selected rule per actor
per priority per day, with multiple priorities representing actions within a
tick. Entities spawned or converted cannot act in their new type until the
next tick. An emit-only rule records an abstract event; real state changes are
recorded only when values actually change.

| Effect | Semantics |
|---|---|
| add / set | Modify existing integer field; add clamps, set must be in bounds |
| transfer | Conserve same-named nonnegative stock between participants, bounded by source and destination |
| approach / wander | One grid-cell movement |
| disperse | Opt-in actor-only movement to an adjacent tile with strictly lower same-type occupancy when sharing a tile; no move if alone or no better tile |
| spawn / convert | Create bounded entity / change type and reset attributes |
| remove | Remove subject |
| emit | Record explicitly abstract event |

Every effect has op, side, attr, value, type; unused attr/type are empty
strings, unused value zero. Convert and remove must be last in a rule.
There are no scripts, loops in authored rules, filesystem access, network
requests, floating arithmetic, arbitrary callbacks or dynamic code.

A rule can react to changes from earlier rules, allowing generated interactions
and multi-stage transitions. Zombie example uses real independent zombie and
infected entities, horde leader following, shelter resource transfer, scavenging,
and generated abstract rescue requests. It is not a full disease model,
physics simulation, or full classic quest subsystem.

## Testing and balancing

Trial executes two independent deterministic worlds and compares canonical
digests; for a living clock it advances all 24 substeps in each day and
reports day-boundary populations (not every intermediate peak), rule activations, observable changes,
inactive rules and capacity limits. Rule activation counts include all emitted
events during the trial, not only the retained journal; observable changes
exclude emit-only events. Python callers can inspect `GenesisWorld.last_activity`
for detached counts from the most recent successful advance batch. These
counters are transient (empty on creation or restore), not part of save format
or canonical replay digests. Balance compares a finite probability grid
for one rule against a desired type count for a single seed; it returns all
candidate scores and the selected editable pack. This is a measurement aid,
not a guarantee of equilibrium or multi-seed optimality.

### Simulation Testing Lab

Use the Studio Simulation Testing Lab panel before creating a world, or run
the CLI above on any validated pack, including model-generated packs.
Python integrations can call `from evercore.genesis_lab import lab` and
`lab(pack, seed=42, seeds=3, days=10)` for a structured JSON-compatible
report. Each of 2–8 consecutive seeds runs independently for 1–100 days
(1–20 in Studio); the aggregate experiment shares the existing bounded
single-trial work budget. Excessive experiments and seed overflow are
rejected before allocating a world. The same validated pack and arguments
produce identical reports: every day's canonical digest and activity counters
are checked against a replay restored from the initial snapshot. A mismatch
fails the entire experiment. No model calls, automatic tuning, save writes
or runtime dependencies are introduced.

The report includes the canonical pack digest, per-seed final world digest,
rule event and real state-change totals, rules inactive in all seeds or
intermittent across seeds, and emit-only/no-change signals. Population
includes **all entities**, including objects; the lab records initial,
peak, minimum, and final counts, types lost by the final day, capacity
reached (including day zero), per-initial-type decline and disappearance,
and the first sampled day at or below half
the initial population or at zero. These signals do not mean every such
world is unbalanced. For example, the loss of a fictional infected entity
through conversion might be intended.

Spatial diagnostics apply to every validated pack, not just farming. For
each defined type, the lab and trial record peak same-cell occupancy. For
types moved by authored rules, at least four of the same type and at least
half of that type sharing one tile on three consecutive day-zero/end-of-day
samples triggers a sustained crowding warning. Static objects are not
flagged; legitimate gatherings and fictional hordes remain possible. The
Studio shows current gatherings and exact co-location counts instead of
overlapping identical sprites. For unintended congestion, distribute
initial locations, use nearby interaction radii and persistent goals, and
opt in to an actor-only `disperse` rule when appropriate. Each dispersal
effect counts toward the same quadratic interaction budget as targeted
rules. Existing packs and saves retain their authored mechanics.

For attributes explicitly used by transfer rules, the lab reports initial
and final totals across participating entity types, final per-type totals,
net change, and the first day when all variable-range holders are at the
floor, all at the ceiling, both bounds are occupied, or all holders are
absent. Pressure sampling includes day zero and end-of-day snapshots;
fixed-range attributes contribute to totals but not pressure flags.
Other effects may intentionally create, remove or reset stock, so a change
in the aggregate is not proof of a broken transfer. The lab diagnoses
the submitted pack, not the quality of the original prompt, and does not
prove long-run equilibrium or detect every possible failure. Rerun after
editing and review detailed findings against the intended mechanics.

CPU limits include capacity, rule count, target-search worst-case budget, bounded
advance batch and sandbox work caps; events keep a rolling 2048-record causal
history. Pruned parent links are dropped. SQLite snapshots use checksum, identity
and compare-and-swap revision; recovery and backup are validated. Checksums are
not signatures. Never load untrusted databases in a privileged process.

Studio is local-only and uses classic Studio's Host/Origin/token, strict JSON,
request size, CSP and loopback transport. No remote service or model credentials
are required. Ollama uses the existing bounded loopback-only transport.
Full independent security, accessibility, model quality and performance review
remain separate acceptance tasks. Use the classic release for stable production
local API integration until Genesis acceptance is complete.
