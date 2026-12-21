# Upstream research and reuse decisions

Reviewed 2026-12-21 using public repository READMEs and selected source/license files through GitHub. This is a targeted architectural review, not a clone, execution, or complete code/security audit. The following decisions are original implementations of general ideas, not forks.

| Reference | Verified observation | Decision for Evercore |
|---|---|---|
| [AcerCristea/Neighborly](https://github.com/AcerCristea/Neighborly) ([original](https://github.com/ShiJbey/neighborly)) | MIT license; agent-based settlement generations, personal and global event histories. Examined `src/neighborly/simulation.py` and `life_event.py` (life event blob 3be51826454ca061a1ee5a32c1a2499f3d93bcf3). Original research repo archived; fork is separate. | Record both bounded agent memory and append-only causal events. Do not import its dependency-heavy ECS into this preview. |
| [smithd36/biomata-engine](https://github.com/smithd36/biomata-engine) | Apache-2.0 text; separate orchestration, world, brain and host interfaces. Examined `src/engine/simulation.py` (blob c3debde1d1abdc7e9377f9b784f8849a388dbbf1) and package metadata. | Headless core, narrow adapter, explicit seed and resumable snapshot; avoid mandatory LLM/WebSocket dependencies. |
| [hongyun1312/HolzynActor](https://github.com/hongyun1312/HolzynActor) | README reports Apache-2.0; technical README (blob 43e7310aac097ac0d73e6b9b4357c48d4eaeb1f9) explains plugin modules. Core progression depends on model calls. | Keep canonical facts separate from any future optional prose model. No model calls in deterministic runtime. |
| [RyanBabij/WorldSim](https://github.com/RyanBabij/WorldSim) | README describes history simulation, tribes and separate observatory/adventure modes; license statement says public domain but plans possible changes. | Provide an observer view and separate future player-facing client. No code reuse. |
| [evennia/evennia](https://github.com/evennia/evennia) | BSD-3-Clause license inspected; extensible multiplayer text-game framework. | Potential integration target; do not reinvent networking inside alpha core. |
| [siftystudio/viv](https://github.com/siftystudio/viv) | LICENSE.txt explicitly restricts commercial use absent paid permission. | Exclude code, assets, language and APIs entirely; general story-selection concept only. |

## Differentiation hypothesis

Combine causal facts, resource-conserving interventions, deterministic replay, a minimal local runtime, and a usable inspection path. This is a product hypothesis rather than a claim that competing projects lack these features or perform worse. Run apples-to-apples benchmarks before making performance comparisons.

## Future collaboration

Offer upstream contributors respectful credits and narrowly scoped, tested interoperability proposals. Any vendoring must pin a revision, review all transitive licenses, preserve required notices, document modifications, and obtain maintainer approval. A compatibility adapter is preferable to a fork absent a clear technical reason. Do not imply that upstream maintainers endorse this project.
