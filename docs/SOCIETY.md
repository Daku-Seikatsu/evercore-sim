# Living Societies (v0.6 preview)

Start with a new database:

```sh
python -m evercore studio societies.db
```

The new-world form offers Living Societies alongside Living Geography and faction trade. Choose offline or your local Ollama planner, generate and press play. Inspect settlements in the society panel and select residents to view ambitions, current goals, parents, household, partner and children. Elections and policies link to real event ancestry.

CLI example:

```sh
python -m evercore generate societies.db --backend offline --society --spatial --trade --prompt "Five settlements with 300 inhabitants in a harsh frontier" --days 365
python -m evercore society societies.db
python -m evercore society societies.db --agent 1
```

Python consumers can call `world.get_society()` (enabled flag, bounded town summaries and recent social events) and `world.get_social_agent(id)` (motives and family references, up to 100 child IDs with total count). The local JSONL protocol supports `{"op":"society"}` and `{"op":"social_agent","id":1}`. Legacy worlds report society disabled; requesting a social-agent profile in those worlds raises a validation error.

## Mechanics

- Fixed ambitions (service, adventure, prosperity, mastery, security) derive from seed and NPC ID. Current goals reflect health, energy, age, local conditions and ambition. Low health and security influence the rest threshold; service/adventure/prosperity/security influence eligible quest agent selection. Mastery and other inclinations also influence career and skill choices. This is bounded rule-based behavior, not unconstrained individual AI reasoning.
- Local reciprocal affinities form and deepen friendships. Each weekly cycle can form one adult co-resident partnership per town using existing affinity and age proximity. Direct parent/child and sibling matches are excluded. Partners maintain affinity; annual births select eligible established pairs and link the birth to the household formation. Parentage is abstract, with no simulated sexual activity. A household persists historically; no divorce, inheritance rules, remarriage or detailed parenting routines yet.
- Every 90 days eligible adult residents elect a steward from up to three candidates chosen by reputation and skill. Votes depend on affinity and candidate attributes. Elections also occur during a weekly cycle if a steward has died or is missing. The council selects relief, security or development based on shortages and threats. A weekly grant transfers available treasury gold to a relevant resident; reserve and personal balance limits prevent overspend. Gold changes are real, but grants do not themselves buy goods or heal an NPC.
- Every 28 days, a town may retrain one available worker in response to shortages, road danger or a surplus of farmers. A worker can improve skill through actual work; mastery inclination influences selection. Busy quest/caravan/exploration participants are not candidates for retraining.
- These events enter the existing causal graph. Family, elections, policy, payments, careers, skill milestones, quests and trade all run without further language-model calls. The story display traces recorded events, not AI-authored prose.
- The mechanic flags are explicitly selected; the prompt planner remains limited to validated scenario fields. A prompt cannot create new constitutions, political ideologies, executable mods or arbitrary profession systems.

## Save compatibility and safety

Schema 5 applies only to society-enabled worlds. Geography and trade remain independently optional; older schemas 1–4 read and advance with original behavior. Existing files are not silently converted. Prior versions cannot read schema 5. Household founders, town IDs, election votes, policies and event references are validated on restore; the seed-derived motivations are regenerated. Households are bounded by historical agent count; councils at most 32. No external network or executable data is added; Studio remains local loopback only.

Verification and limits are recorded in [QA.md](QA.md). Browser rendering and real local Ollama inference require independent acceptance. This is not a full sociological model or a multiplayer server.
