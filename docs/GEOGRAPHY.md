# Living Geography (v0.5 preview)

Start from a fresh database:

```sh
python -m evercore studio geography.db
```

Select Living Geography and (optionally) faction trade, describe a world, and generate with Offline or a local Ollama model. Press play; inspect settlements, dots, quests and events. Zoom using +/- or mouse wheel; pan using buttons or drag; select an NPC via the list or a visible dot and press Track on map. Stop tracking or reset view at any time. The map shows at most 1,000 live markers, prioritizing travelers; a separately tracked resident may be shown outside that sample.

CLI example:

```sh
python -m evercore generate living.db --backend offline --spatial --trade --prompt "Create five villages with 300 people in a dangerous frontier" --days 0
python -m evercore studio living.db
```

## Actual simulation

- A 48×32 integer grid is generated from the seed with a separate PRNG, coarse forest/hill noise and meandering river. Town centers and one nearby exploration landmark per settlement are deterministic. Weighted four-neighbor A* uses plains, forest, hills and river-crossing costs. River crossings represent abstract fords, not a hydrology or bridge simulation.
- Progress advances by up to 12 grid edges per simulated day, with positions derived from canonical dates and paths. A quest travels from its assigned NPC's home via the donor (relief) to the recipient or patrol location. Completion requires both the original due date and travel arrival before the deadline. Causal arrival events precede deliveries or patrol outcomes. Relief food is transferred when the quest completes, not separately escrowed during its journey.
- On weekly trade dispatch, a free merchant from the seller travels with up to 1,000 reserved food. Buyer payment is reserved at departure. Food and gold are included in in-transit escrow; both are delivered/paid at arrival (no double-credit), then the merchant returns. If the merchant dies, undelivered escrow returns to the original towns. A route with an active shipment cannot dispatch again; travel does not dynamically reroute or suffer raids after departure. A full destination waits with escrow intact.
- Unassigned adventurers discover one local landmark per settlement, producing a causal departure/discovery history and return trip. Settlement footprint derives from living population (up to 25 land tiles, shared land prevented); existing demography drives visible growth/contraction.
- Resident positions reflect daily work/rest and home locations; they are discrete daily samples, not a frame-by-frame locomotion or collision system. Home settlement membership remains unchanged while traveling, and home resources still feed travelers. Quest NPCs return home abstractly after resolution. No permanent migration between towns, building construction, player-controlled combat, editable terrain, loot/dungeons or 3D rendering yet.
- The prompt planner still compiles existing bounded scenario fields. Geography is explicitly selected and seeded; exact prompt-specified mountains, rivers, layouts, cities and spatial mechanics beyond these constraints are not promised. Offline generation is keyword-based, local Ollama is optional; no AI calls inside ticks.

## Storage and safety

Spatial saves use schema 4, storing only bounded shipment, expedition and discovery records; terrain and paths reconstruct from seed. Optional trade records are retained. Schema 1–3 still load and advance with prior behavior; older versions cannot open schema 4. Existing databases do not silently opt in. Restore validates IDs, route endpoints, escrow ranges, causal event kinds/times, discovery references and double-assignment. No arbitrary map URLs, uploaded code or remote network access. Studio remains loopback only with its existing Host, Origin, token and CSP protections. Do not expose to the Internet.

Verification: see [QA.md](QA.md). JS syntax, HTTP integration, map data and deterministic replay were verified; real browser rendering and actual Ollama inference require independent acceptance.
