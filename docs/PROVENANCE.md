# Provenance and ownership

- Original project authored with AI assistance at the direction of the prospective maintainer; no claim that AI-authored material alone is copyrightable.
- Research sources are credited in RESEARCH.md. No third-party source copied, vendored, or linked at runtime. No existing game's characters, art, story, layout or music reused.
- License proposal: Apache-2.0, for commercial and non-commercial adoption. Maintainer should review authority and licensing before public distribution.
- Decisions: Python rather than C# for this initial headless implementation because Python is available locally and enables zero runtime dependencies; SQLite; plain JSON IPC; no mandatory LLM; no unsafe dynamic plugins; static HTML inspector; bounded simulation scenario.
- No third-party runtime packages. Build backend setuptools, Python runtime and GitHub Actions are external tools; check their licenses and version pins when distributing binary artifacts.
- Project name is provisional. Repository availability is not a trademark search. Check naming, terms, and rights before taking sponsorships or selling integrations.
- Keep maintainer-owned accounts, portable backups, documented contributors, and accurate attribution. Do not claim legal ownership or exclusivity based solely on this record.

- Salt Meadows and Short Granaries are original, AI-assisted JSON examples. The settlement names and starting stocks are fictional. No external data or game assets are included.

- v0.3: original data-only prompt compiler, offline keyword planner and direct local HTTP integration authored for Evercore; no third-party model weights or source code bundled. Ollama usage follows its public [structured output documentation](https://docs.ollama.com/capabilities/structured-outputs). The user selects and downloads an external model; verify its license and terms for the intended use. Sample prompts and generated offline names are original project examples.

- v0.4 adds original HTML/CSS/JS Studio assets, a Python standard-library loopback server, and original abstract faction/trade mechanics. No external UI libraries, images, existing-game assets or code bundled.

- v0.5 terrain, pathfinding implementation, map rendering, travel and exploration are original code using Python/JavaScript standard facilities; no external map imagery or game assets included.

- v0.6 motives, co-resident household, governance and career rules and Studio social inspector are original implementations. No third-party code or characters are bundled.

- v0.7 original adventure state and Godot reference client use standard Python/GDScript and Godot's built-in controls and HTTPRequest; no copied or bundled external game assets. Godot is an independently installed development tool (not included in the Python package).

- v0.8 original read-only narrative projections and structured selection renderer use the existing Ollama transport, Python standard library and Studio DOM controls. No external narrative text, characters or assets are bundled. Model weights remain independently installed and licensed by the user.

- v0.8.1 original generic scenario profiles and data-only incident engine. No proprietary fictional names, story text, game levels or assets are included in these profiles. User prompts are not embedded in shipped tests; the regression uses an original thematic example.

- v0.9 custom systems, journal host, Python/Godot clients and Unity/Unreal reference source are original implementations against the respective public engine APIs. No engine binaries, existing game assets, credentials or proprietary plugins are bundled.

- v1.0.0rc1 political affiliation, treaty assistance, specialty assignments, terminal policy and gateway authorization are original bounded data-only Python implementations. Test tools use independently installed Godot and test-only Playwright; these are not shipped runtime dependencies. No proprietary engine binaries, assets or model weights are bundled.

- Loopback HTTPS reference and ephemeral-certificate acceptance use Python standard-library TLS/HTTP and the independently installed OpenSSL CLI. No certificate, key, external service, or credential is shipped.

- v1.0 release staging adds a pinned axe-core 4.10.3 automated accessibility scan (test-only, installed by CI, not vendored or shipped). It runs on disposable synthetic local worlds in a separate browser context; the existing smoke continues to enforce the normal CSP.

- Genesis candidate: original generic data-only rule runtime, portable packs and local Studio. Fictional zombie and farming examples are independently authored; no assets, external source or model weights bundled.

- Genesis trial activity accounting and dense-world regression are original AI-assisted code using Python standard-library counters; no third-party source, model weights or assets bundled.

- Genesis Simulation Testing Lab diagnostics, Studio summary and regression fixtures are original AI-assisted standard-library code; no added dependency, model weights, external data or assets.

- World Architect contract evaluator and procedural isometric map are original AI-assisted code using Python and Canvas standard facilities. The visual direction is inspired by a user-provided market scene; no third-party artwork, character models, game assets or external runtime dependencies are copied or bundled.
