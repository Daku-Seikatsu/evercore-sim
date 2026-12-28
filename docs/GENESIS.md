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

Open the printed loopback link. Select Offline examples to try the zombie or
farming pack without a model. Select Local Ollama to compile novel mechanics
from a fictional description. Generate, inspect/modify the pack, run a trial,
then create the world. The offline compiler is deliberately limited: it chooses
one of two example packs and **does not interpret arbitrary prompt details**.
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
digests; reports daily populations, rule activations, observable changes,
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
