# Continue here — v1.0 local-engine release staging

Maintainer approved a stable local-engine release on 2026-12-22. Unity and Unreal source adapters and public hosting remain experimental. Do not claim acceptance of these features.

Previous candidate b3a7ad5 passed real Ollama 0.40.21/Qwen3 4B acceptance: exact requested counts (3/90 and 5/150), exact replay and grounded dialogue. See [run](https://github.com/Daku-Seikatsu/evercore-sim/actions/runs/50960247980). Earlier Godot 4.8 native headless acceptance passed; graphical compatibility across target engines is not certified.

1. Verify final release-version CI across all supported OS/Python combinations, browser and legacy journal, installed package and real-model acceptance.
2. Tag/release only the verified revision after the gates pass; no public deployment.
3. Promote Unity/Unreal or public hosting only after the separate acceptance gates in docs/INTEGRATION_ACCEPTANCE.md.
4. Independent accessibility/visual review and broader model/device coverage remain follow-up work; do not claim certification.

See docs/RELEASE_CANDIDATE.md for the supported contract and docs/QA.md for historical test results.
