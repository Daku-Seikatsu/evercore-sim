# Candidate QA — 2026-12-21

Core implementation commit c0db644abebac8296ea2b2c198635c2bcb24e8ac:
- Linux Python 3.12: 126/126 tests passed, including new feature, journal and reader credential cases; 365-day default benchmark restored exact digest.
- Systems workload (200 initial agents, 20 commits): snapshot 0.0747 s, 114,688 bytes, load 0.0023 s; journal 0.0642 s, 61,440 bytes, load 0.0299 s. Identical digest d087b67e7f8415cd561ed1aa0f7e554c4011707ecd8279d51c2c08600d7ad252. Single CI-runner measurement, not a general performance improvement claim.
- JavaScript syntax passed.
- Original browser job failed installation because ubuntu-latest had moved to Ubuntu 26.04. The corrected Ubuntu 24.04 browser job succeeded on commit 056d42069acb8ae61701142f6a1f7edbd21bd73d: visual editor loaded, added a resource, validated and created the world.
- These are preview verification results. The local executor was unavailable. Unity/Unreal compilation and graphical playtests, actual local Ollama inference, full responsive/accessibility validation, security review of a remote architecture and independent performance profiling are not complete.
- Added real baseline checkpoint/journal replay workflow. Verify its actual run and current commit's CI instead of treating the test script itself as evidence.

Release recommendation: retain draft until mandatory release gates are met. No production deployment.
