# Candidate QA — 2026-12-21

Core implementation commit c0db644abebac8296ea2b2c198635c2bcb24e8ac:
- Linux Python 3.12: 126/126 tests passed, including new feature, journal and reader credential cases; 365-day default benchmark restored exact digest.
- Systems workload (200 initial agents, 20 commits): snapshot 0.0747 s, 114,688 bytes, load 0.0023 s; journal 0.0642 s, 61,440 bytes, load 0.0299 s. Identical digest d087b67e7f8415cd561ed1aa0f7e554c4011707ecd8279d51c2c08600d7ad252. Single CI-runner measurement, not a general performance improvement claim.
- JavaScript syntax passed.
- Original browser job failed installation because ubuntu-latest had moved to Ubuntu 26.04. The corrected Ubuntu 24.04 browser job succeeded on commit 056d42069acb8ae61701142f6a1f7edbd21bd73d: visual editor loaded, added a resource, validated and created the world.
- These are preview verification results. The local executor was unavailable. Unity/Unreal compilation and graphical playtests, actual local Ollama inference, full responsive/accessibility validation, security review of a remote architecture and independent performance profiling are not complete.
- Added real baseline checkpoint/journal replay workflow. Verify its actual run and current commit's CI instead of treating the test script itself as evidence.

Release recommendation: retain draft until mandatory release gates are met. No production deployment.

## v1.0.0rc1 local follow-up
- Previous GitHub platform candidate (c46dea8): all 11 workflow jobs passed, including Chromium and genuine v0.9 journal replay.
- Local Python 3.12.16: 132 tests passed; genuine local v0.9 journal and future replay matched exact digest `28318356581bee00f0cf2a0f4ce6b89fb2583520d4ede614922360630fd4e6d5`.
- Godot 4.8 headless native host: query/advance, stale revision, reader query and denied reader command, persistence and exact recovery passed.
- 10,000 initial agents, 365 days, default systems: 1.6822 s; snapshot verified.
- 1,000 initial agents, 60 systems-enabled daily commits: snapshot 0.5174 s, 458,752 bytes, load 0.0103 s; journal 0.5592 s, 450,560 bytes, load 0.2512 s. Both digest `52b846d073cb44c61fe4d13ebc9109a35facb6bcc3f32c23ba4d4442e0bb753e`. One run, no universal speed claim.
- Local Chromium executable absent; new responsive/keyboard/validation/XSS smoke routed to compatible CI browser runner. Unity, Unreal and Ollama unavailable. No public deployment performed.

### RC1 continuation
- GitHub commit 87588b0: all 11 jobs passed (9 OS/Python combinations, genuine v0.9 journal and Chromium). Browser smoke covered desktop creation, authored specialty toggle, malformed JSON rejection, mobile-width no horizontal overflow, keyboard focus and inert authored markup.
- 20 mixed-feature seeds, 120 days each: 20/20 exact restored replays. Godot Studio adventure join/travel/arrival smoke and headless project startup passed.
- Built the rc1 wheel and installed it into an isolated directory; CLI version verified as 1.0.0rc1.
- Loopback HTTPS gateway acceptance: generated temporary certificate, client verified certificate, cross-world/observer/admin commands denied, stale revision rejected, Origin denied, request limit enforced, persisted recovery exact. Public deployment remains unapproved.
