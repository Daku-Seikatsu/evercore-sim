# Verification report — 2026-12-21

Environment: Linux x86_64, Python 3.12.16. Local results measured on the execution environment, not the user's Windows PC. Timings exclude snapshot restoration and include simulation plus final summary; the snapshot digest and restore check run separately. Single trials, not a comparative benchmark.

| Workload | Seconds | Final population | Events | Completed quests | Snapshot restore |
|---|---:|---:|---:|---:|---|
| 70 initial NPCs, 36,500 days (100 years) | 3.1592 | 150 | 26,352 | 3,147 | Exact digest |
| 1,000 initial NPCs, 365 days | 0.2101 | 1,141 | 225 | 7 | Exact digest |
| 10,000 initial NPCs, 365 days | 1.7425 | 10,000 | 114 | see raw JSON | Exact digest |

Raw output: [century](benchmarks/century-seed42.json), [1,000](benchmarks/1000-agents-seed42.json), [10,000](benchmarks/10000-agents-seed42.json). Century outcome also includes 625 failed, 1,055 expired and 335 cancelled quests. These are real simulation outputs and do not establish narrative quality or long-term balance for every seed.

## Acceptance matrix

- Automated unit/integration tests: **26/26 passed**. Coverage includes reproducibility, different seeds, chunked execution, save-resume integrity, causal relief and patrol, escrow/refund, generation and memory caps, eight two-year seeds, reference tampering, host transfers, CAS, clock rollback, bounded catch-up, corruption, request bounds, and report injection.
- CLI init → run → status → report, JSONL request/reply, autonomous watch with persisted state: passed. Initial stdout truncation by a test pipe generated a broken-pipe error; repeated with full reader passed.
- Wheel built locally without network dependencies; installed into isolated target and version command passed.
- Static HTML inspector generated and JSON escaping unit-tested. JavaScript syntax checked with Node. Browser visual/interaction tests **blocked**: Playwright's browser binary missing and system Chromium launcher had no actual executable. No browser-rendered screenshot or responsive certification claimed.
- GitHub Actions matrix configured with read-only permissions and commit-pinned checkout/setup actions (verified upstream tag refs); not run on GitHub yet.
- Runtime dependency inventory: Python standard library only. Build dependency setuptools; third-party CI actions are pinned. No runtime dependency vulnerability scan performed.
- Authz/authn, HTTPS, CSRF, service rate limits and tenant separation: not applicable to a purely local single-writer MVP; mandatory before network exposing.
- Data: bounded input payload and strict ranges; SQLite prepared statements and CAS; checksum; no encryption; no secrets; output escaping. Recovery tested through save/restore and invalid checksum rejection, not interrupted OS/power-loss fault injection.
- No multiplayer, production deployment, Godot/Unity/Roblox integration, or long-duration hosting claimed.

Release decision: **local experimental preview suitable for developer evaluation; no production/multiplayer approval.** Public release subject to maintainer account access, name and licensing review. Sponsor income cannot be guaranteed.

## v0.2 rerun — rule packs, recovery and observation API

Local environment: Python 3.12.16, Linux x86_64. The v0.1 GitHub Actions run passed Linux/macOS (6 jobs) and failed Windows (3 jobs) because the corruption test retained an open SQLite connection. The v0.2 tests explicitly close connections; no assertion is removed or skipped. The fixed cross-platform matrix must be verified on GitHub before declaring green.

- **46/46 local automated tests passed**, including 20 added tests.
- Legacy replay: loaded a genuine v0.1 snapshot at day 45, advanced to day 90, removed only the new schema metadata, and matched the original day-90 SHA-256 exactly.
- Balanced century: 70 initial residents, 36,500 days, 26,352 events, 3,147 completed quests, 150 living residents, exact snapshot restore. 3.4884 s on this execution environment.
- 10,000 initial NPCs, 365 days: 2.097 s, exact snapshot restore.
- Custom packs: 3 seeds each for Harsh Frontier and Peaceful Homestead, 10 simulated years per seed, all 6 snapshots restored exactly. Harsh completed 286, 288, 325 quests versus Peaceful 21, 69, 31. This is a sensitivity check, not narrative-quality certification.
- CLI smoke: scenario validation, initialization with rule pack, run, agents/quests, backup, migration, and sample host IPC passed. Backup preserved revision and elapsed-time anchor; migration wrote a new checkpoint and left the original schema-1 database unchanged.
- Browser visual test remains blocked in this execution environment. Regenerated the inspector and checked the data/JavaScript syntax.
- Review: new configurations contain only validated scalar settings; no dynamic code, model calls or network endpoints. Observations limit scan to 5,000 and results to 100, return detached records. Backups use SQLite's consistent backup API and verify destination; database corruption is not authenticated against malicious modification. Production service requirements in SECURITY.md are unchanged.

Raw output: [century](benchmarks/v0.2/century-seed42.json), [10k NPCs](benchmarks/v0.2/10000-agents-seed42.json), [custom rule packs](benchmarks/v0.2/rule-pack-batch.json).

Release recommendation: **experimental developer preview**, not production or multiplayer. Existing scenario defaults preserve simulation outcomes; rule-pack format and APIs are not a stable v1 contract.

## v0.3 — Prompt-to-World

Local Python 3.12.16 on Linux, **60/60 tests passed** (46 existing plus 14 new). The new tests exercise a real loopback HTTP connection to a controlled Ollama-compatible fixture, JSON schema payload, exact counts, proportional allocation, validation retries, malformed/oversized replies, unsupported fields, redirect rejection, tool-call rejection, local connection failure, explicit fallback, model-name bounds, deterministic offline plans, budget limits, CLI creation/non-overwrite, JSON export and exact snapshot/replay. No real Ollama model inference was executed; the daemon and model weights are absent in this environment. Actual-model acceptance remains an independent manual step.

The published offline example prompt generated five settlements and 2,000 initial residents, advanced 365 days to 2,034 residents, produced 553 events and 43 completed, 83 expired, 5 failed and 5 open quests. The example plan and inspector are generated from the same prompt and seed 42. Kingdom politics, magic and ruins are disclosed as unsupported. The example is not evidence of AI inference or fully balanced economies.

The Balanced century regression preserves the prior 26,352 events and 3,147 completed quests with exact snapshot restoration. Existing core and save schema are unchanged. Browser visual testing remains unverified; local model behavior can vary. The GitHub Actions matrix is configured for Python 3.11–3.13 on Linux, macOS and Windows.

## v0.4 — Live World Studio and opt-in trade

Local Python 3.12, Linux. **65/65 tests passed**, including 5 new trade and Studio tests. Real local HTTP requests verified new-world creation, step/play/pause, saved-state resume, paginated NPC/quest inspection, event ancestry, fixed asset paths, denied invalid host/origin/token, oversized/duplicate-key payload rejection, and stale writer rollback. Trade tests covered food/gold conservation, allied trust, road blockage, recovery, schema validation and checkpoint replay. JavaScript syntax passed Node check. Wheel built offline and includes all three Studio assets.

A 100-seed batch (70 initial residents per seed, 365 days, trade enabled) restored every final snapshot exactly; 49 completed paid exchanges, 534 blocked-trade trust changes, 996 recovery events, 4 allied routes and 0 rival routes at final checkpoints. This demonstrates functional mechanics, not realistic trade balance or guaranteed alliances. Seed 42's demo had 79 residents, 100 events, 9 completed quests and 39 food units traded on an allied route after a year.

Legacy Balanced century: 70 initial residents, 36,500 days, 26,352 events, 3,147 completed quests, exact previous digest `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558`, 3.4054 seconds. Existing default behavior and schema-2 snapshot representation preserved.

Browser interaction/visual acceptance blocked: Chromium launcher exists but the real browser binary is missing. Ollama model weights/daemon unavailable; v0.3 transport fixture tests still pass. No production/multiplayer or remote exposure approval.

## v0.5 — Living Geography

Local Python 3.12, Linux: **72/72 tests passed**, 7 new geography tests plus spatial generation in the existing real loopback HTTP workflow. Tested seeded grid and weighted path adjacency, position progress, disjoint population footprints, escrow conservation before/after delivery, causal arrival, exploration/discovery and restore, quest travel gating, invalid record rejection, legacy schema compatibility, map observations and tracking. Node JavaScript syntax check passed, and offline wheel build included geography and Studio assets.

100 seeded one-year spatial trade worlds restored exactly (300 discoveries, 1,017 quest arrivals and completions, 121 caravan departures, 117 completed trade deliveries; 4 departures had not completed by the final checkpoint or had been cancelled). Legacy Balanced century retained the exact v0.4 digest `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558`, 26,352 events, 3,147 completed quests. The Chromium launcher still has no executable; actual user-facing browser rendering and local Ollama model inference remain unverified. No public/multiplayer deployment approval.

## v0.6 — Living Societies

Local Python 3.12/Linux: **79/79 tests passed**, seven additional tests and society-enabled live HTTP workflow. Covered households, linked births, reciprocal affinity, elections, policy/grant conservation, ambitions and rest, demand-driven careers, busy-worker exclusion, exact mid-run replay, optional feature combinations, snapshot rejection, CLI/Python/JSONL observations and Studio social inspection. JavaScript syntax check passed; offline wheel included society module and Studio assets.

100 one-year spatial/trade/society worlds were advanced to day 180, restored then advanced to day 365 and compared against uninterrupted runs; all digests matched. Aggregate results: 3,377 households, 1,500 elections, 15,847 treasury grants, 4,195 skill improvements, 697 policy changes, 94 career changes, 888 births, 1,001 completed quests. These are reproducible functional results, not evidence of social realism. Legacy 100-year benchmark retained exact digest `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558`, 26,352 events and 3,147 completed quests.

Browser visual acceptance remains blocked by missing real Chromium executable; actual Ollama inference remains untested. Existing HTTP, model fixture and security tests pass. No production/multiplayer certification.

## v0.7 — Living Adventures

- Local: **89/89 Python regression and integration tests passed** (79 existing, 10 new). Includes exact command validation and atomic rejected actions, inventory conservation, equipment and combat retreat/success, causal patrol cancellation, player travel/exploration, local relief and patrol escrow, NPC competition, save restore, HTTP CSRF and stale revision rejection, and the unjoined equivalent v0.6 snapshot.
- 100 seeds (0–99): all geography/trade/society/adventure-enabled worlds joined actor 1, traveled, conditionally explored, restored mid-run and advanced to day 60 with identical digest for each restored pair.
- Legacy century benchmark: 36,500 days, 26,352 events, 3,147 completed quests; exact restored digest `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558`, matching the previous baseline. 3.5703 seconds in one local trial.
- Godot 4.8: headless editor import and main scene launch passed. Live headless smoke against a fresh loopback Studio database passed authenticated connection, join, travel, step 20 days and arrival.
- Studio JavaScript syntax passed. Real browser interaction attempt was blocked: Chromium launcher exists but executable `/usr/lib/chromium/chromium` is absent. No visual certification. Actual Ollama model inference not rerun; existing controlled transport and offline fallback tests passed.
- No new Python runtime dependencies. Security review and original loopback protection tests retained; new commands enforce strict fields/types, ownership, state revision and bounds. Not approved for remote deployment, multiplayer or untrusted save ingestion. Godot graphical playtest, independent usability and narrative quality evaluation remain outstanding.

## v0.8 — Living Narratives

- Local regression suite: **99/99 passed** (89 existing and 10 new). Coverage includes retained personal memories vs public reports, scope and bounds, same-root quest chains, actual ancestral arc links, discovery history, old report cutoff, malformed input, validated local model selections and rejection/fallback, HTTP token and field enforcement, read-only persistence and asynchronous narration during a tick.
- 100 mixed-feature seeds: narrative observation did not mutate any digest, and save/restore followed by 30 further simulated days matched every pair. Legacy hundred-year benchmark produced 26,352 events, 3,147 completed quests, exact restoration and unchanged baseline digest `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558` (4.134 seconds, one local trial).
- CLI offline generation, arc index, conversation and public reports passed; JavaScript syntax passed. Controlled loopback Ollama-compatible fixtures verified selection, redirects and tool-call rejection. Actual model inference not tested because Ollama is absent. Chromium system executable remains absent; graphical browser acceptance not claimed.
- v0.7 GitHub matrix later completed 9/9 green. v0.8 matrix is tracked independently on its own commit. No runtime dependency added, existing schemas unchanged. Not approved for production multiplayer.

## v0.8.1 — Scenario relevance

- 106/106 local tests passed (99 existing plus 7 new). Dystopian scenario regression, distinct profiles, explicit climate preservation, validated local model fixture template, malformed authoring and restore tampering, real stat effects and reward conservation, combined-feature replay.
- Original dystopian regression (14 settlements, 420 initial residents, 365 days, seed 42): 2,149 requests (1,988 completed, 153 failed, 8 accepted), zero drought, road raid or default food-shortage events. Types: 564 labor dispute, 464 restricted market dispute, 393 inspection, 300 community aid, 222 civic protest, 113 competitive preparation, 91 industrial, 2 annual competition. These represent abstract incidents, not modeled political institutions or arena matches.
- All 20 mixed-feature restored replays exact. Legacy century benchmark preserved digest `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558`, 26,352 events and 3,147 completed quests.
- JavaScript syntax and controlled local Ollama transport verified. No actual Ollama model or graphical browser acceptance performed. New schema 7 is opt-in; no additional runtime dependency.

## v0.9 — Platform preview

- **116/116 local automated tests passed**, including 10 new platform tests: stock production/conversion/caps, transfer conservation, malformed definitions and tampered restore, offline and controlled model schema, journal compaction/restart/stale revision/corruption/backup and abrupt uncommitted transaction process exit, authenticated native HTTP and Python client, Studio authored scenario validation/export. All 106 old tests retained.
- 20 full-feature seeds restored and advanced exactly. Legacy century digest remained `998c6bd950d80928d14f7bc7784d1978ac509eec0214d4a193052ca26242a558` (26,352 events).
- Native Godot 4.8 live headless smoke passed authenticated query and revision-checked advance. Python package built; JS syntax passed. Unity and Unreal runtimes unavailable; reference source not compiled or accepted. Actual Ollama model and graphical browser still unverified.
- Reproducible benchmark `python -m tools.journal_benchmark --days 60 --agents 1000`: 1,000 initial agents, 60 daily commits, exact same final digest. Snapshot 0.6987 s, final file 458,752 bytes, load 0.0132 s; journal 1.0905 s, final file 450,560 bytes, load/replay 0.5729 s. One local run; not a write-amplification measurement or scalability proof. Journal trades fewer full snapshot writes for replay and digest CPU, not current speedup.
- v0.8.1 GitHub CI completed 9/9. v0.9 CI independently tracked. No production multiplayer approval.

## v1.0.0rc1 release hardening follow-up

- 133/133 local Python tests passed, including a new real hard-link database alias rejection regression. Verified HTTPS certificate and authority acceptance, exact actual v0.9 journal/future replay, and native Godot 4.8 host acceptance passed. JavaScript syntax check passed.
- Browser focus retention, skip navigation, inspector pressed state and dashboard overflow checks added. The local Playwright run is blocked before browser startup by a missing executable; updated browser CI must pass before claiming browser acceptance for these changes.
- Actual-Ollama smoke requires an installed executable and local model daemon; it reported BLOCKED in this workspace. Unity reference null input guard is not compiled or accepted here.
- Separate independent security/operations review, full final matrix, broader visual/accessibility review, and native Unity/Unreal testing remain mandatory gates. Final stable release not approved.

## v1.0.0rc1 Studio transport hardening

- Previous checkpoint `f500b78`: GitHub CI run 50768897254 completed 11/11 after retrying a cancelled macOS job that had not started. This is evidence for that checkpoint, not the updated commit.
- Local regression 134/134: added actual HTTP duplicate-header, malformed length, transfer encoding and truncated-mutation tests with state/revision preservation and post-rejection recovery. HTTPS gateway, actual v0.9 journal replay and Godot 4.8 native host smoke passed.
- Unity, Unreal and Ollama are still unavailable. This is developer-side validation, not an independent public-deployment review. The final release remains unpublished.
- CI run 50954843339 caught a Windows Python 3.12 client-side connection abort during the malformed-header test. The server can close before consuming rejected request bodies. The fixture now sends only headers for header-only rejection cases, retaining a separate actual truncated mutation test; exact rejection status and no mutation remain required. Re-run the new commit on Windows before marking the gate passed.

## v1.0.0rc1 persistent stress regression

- Local 136/136 tests passed. Promoted the 32-way concurrent gateway revision test and 18 representative mixed-setting replay subcases to the automated suite. The larger manual sweep previously passed 72 cases; it remains a separate extended test.
- The concurrency test requires one accepted action, 31 stale rejections, a single revision increment and exact restored digest. The replay test requires exact continuation after a mid-run snapshot with geography, trade, society, adventure and custom systems enabled.
- This change adds test coverage only; it does not claim native Unity, Unreal, actual Ollama or independent deployment approval.

## v1.0.0rc1 native acceptance fixture

- 138/138 local tests pass. The generic disposable loopback fixture validates exactly one world advance, exact canonical digest, persisted revision and a separate validated backup. A no-op subprocess returning success fails acceptance.
- The fixture self-tests use Python; a separate live run with the existing Godot 4.8 native smoke succeeded. This demonstrates the host fixture only, not Unity or Unreal compatibility.
- Native tools remain unavailable in this workspace. No engine assets or credentials have been added.

## Actual Ollama regression — draft scope

- Real Ollama 0.40.21 runner (run 50959003660) downloaded and verified Qwen3 4B, digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`, but failed to plan a basic world after two attempts: the unrequested systems object contained a non-resource objective with a resource identifier. The strict scenario validator correctly rejected it.
- Fix: omit the custom-systems schema for basic requests, reject unrequested systems at compilation as well, and include it only for the systems option or explicitly named custom-resource/recipe requests. The opt-in model fixture now opts in explicitly. No scenario validation rule is relaxed.
- Added loopback regression for unsolicited malformed systems, retry and explicit custom-resource schema. Local 139/139 passed. A fresh live model run is required before acceptance.

## v1.0 local release scope and candidate real-model acceptance (2026-12-22)

- Candidate b3a7ad5: [Actual Ollama acceptance](https://github.com/Daku-Seikatsu/evercore-sim/actions/runs/50960247980) succeeded on Linux with Ollama 0.40.21 and Qwen3 4B (digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7). Both independent plans had the requested 3/90 and 5/150 settlement/population counts, exact deterministic continuation and grounded dialogue, with no fallback. Case times 77.5 and 112.78 seconds on that runner.
- Stable local-engine scope approved by the maintainer; Unity, Unreal and public hosting are experimental. Final release-version CI, wheel install, model and browser/a11y scans must pass before tagging. No independent accessibility or public-deployment certification is claimed.

## Genesis v2.0.0rc1 development candidate

- Linux Python 3.12.16: 151/151 tests passed (139 original plus 12 Genesis test methods, including a novel custom crystal domain, stock conservation, infection transitions, horde following, causal history, strict schema failures, bounded event log, CAS, mismatched pack rejection, corruption and loopback transport checks).
- 10/10 exact continued replays across five seeds each for zombie and farming packs (20-day save/restore followed by 5-day continuation). Local total elapsed 13.607 seconds, not a scalability claim.
- Classic 365-day benchmark and exact snapshot validation passed (digest f2aad4a4f2f73388da25adf6bf7687f4f2a1bdfa868ebc83d8378390b1550ca3).
- Genesis CLI plan/create/run/backup/export and identical canonical pack file roundtrip passed after stabilizing export key order; installed 2.0.0rc1 wheel and all three packaged Genesis assets verified. JavaScript syntax check passed.
- Real inference and graphical browser acceptance are separately scripted but not run locally; Chromium launcher exists without its binary, Ollama unavailable. Stubbed model validation is not evidence of real inference. No public deployment or full accessibility certification.
