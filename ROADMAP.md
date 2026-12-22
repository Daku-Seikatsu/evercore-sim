# Open core, transparent development

Our goal is a useful, testable simulation toolkit, not an impressive list of unimplemented systems.

| Milestone | Deliverable | Evidence needed |
|---|---|---|
| 0.1 preview — published | Deterministic worlds, two causal quest types, inspector | Seeded tests, century run, documentation |
| 0.2 preview — published | Declarative rule packs, validated save migration, host observations, backup | 3 original settings (Balanced + 2 packs), fixture migration, benchmark runs; community contributions still needed |
| 0.3 preview | **Prompt-to-World flagship:** local AI planning, offline fallback, validated scenario export | Exact supported counts, local transport and replay tests; independent actual-model testing needed |
| 0.4 preview | Live World Studio; opt-in settlement factions, adjacent food trade and bilateral trust | Local API, conservation, save/replay and security tests; independent browser and model acceptance needed |
| 0.5 preview | Living Geography: terrain, travel, caravan escrow, exploration and map tracking | Conservation, seeded replay, HTTP/UI asset tests; browser/model acceptance outstanding |
| 0.6 preview | Living Societies: motives, households, elections, policy budgets, profession changes and social observations | Conservation, replay, family and election validation; independent browser/model acceptance needed |
| 0.7 preview | Living Adventures: playable resident, journey, inventory, combat, quest competition; Godot demo and typed client | Headless SDK integration and HTTP tests; independent graphical playtest still needed |
| 0.8 preview | Living Narratives: causal arcs, NPC dialogue, grounded public reports, optional local evidence selection | Read-only replay, controlled local model transport, independent model and browser acceptance still needed |
| 0.9 preview | Declarative resources/recipes/levies/objectives, native loopback host, incremental journal, scenario editor and SDK references | Live Python/Godot, recovery and replay; remote/multi-user hardening and Unity/Unreal acceptance pending |
| 1.0 | Stable API + maintained docs and tutorials | Final local CI, real Ollama smoke, package and browser checks, documented support policy; Unity/Unreal and public hosting experimental |

## Genesis development track

| Phase | Implemented candidate scope |
|---|---|
| 1.1 | Custom entities, integer attributes, data-only mechanics DSL |
| 1.2 | Prioritized rules, target selection, interactions, causal state changes |
| 1.3 | Replay trial, inactive-rule report, bounded probability tuning |
| 1.4 | Dynamic Studio authoring/inspection, portable mechanics packs |
| 2.0 candidate | Local model compiler and independent Genesis runtime; external acceptance remains pending |

See [Genesis](docs/GENESIS.md) for explicit constraints. General purpose within supported primitives does not mean arbitrary game generation.

## Sponsorship strategy

1. Publish a concise demo, reproducible seeds and benchmark methodology; never promise features that do not exist.
2. Invite developers to try the 5-minute example. Collect issues using templates. Respond to defects and credit contributors.
3. Publish a monthly public changelog and goals, honest status and use of sponsorship funds.
4. Enroll through [GitHub Sponsors](https://github.com/sponsors/accounts). Philippines is listed as supported in GitHub's official documentation. Account owner must verify eligibility, complete profile, tax/banking details and 2FA, and receive approval.
5. After approval, create `.github/FUNDING.yml` from the example, with the verified maintainer username. Do not advertise an active Sponsor profile before approval.
6. Optional suggested tiers (USD/month; maintainer decides): $3 supporter (thanks), $10 builder (monthly progress and optional recognition), $25 patron (credits and feedback sessions as capacity permits), $100 studio (acknowledgement, no promised custom work or SLA).

Success metrics to track: weekly active integrations reported voluntarily, time to first successful run, reproducible defect turnaround, external contributors, repeat sponsors, and release cadence. No bought stars, bots, spam, fake reviews, or gating fixes behind sponsorship. No sponsorship income is guaranteed.

First 30 days: create repo, demonstrate preview, invite targeted feedback respectfully, fix onboarding bugs, publish first tagged preview. Next 60 days: deliver one useful integration and an externally authored scenario; publish roadmap progress and a maintainer update.
