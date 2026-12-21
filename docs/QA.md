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
