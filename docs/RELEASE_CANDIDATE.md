# Evercore 1.0 — local support contract and release gate

## Stable local contract

The supported local boundary is the Python public exports, scenario JSON and schema 1–8 read compatibility, version-1 JSONL observations/allowlisted commands, and the authenticated loopback host version-1 API. The core is deterministic for the same supported feature flags, seed, Python behavior and command sequence. New additive fields must not change historical default snapshot representations. Breaking transport contracts require a new API version. Back up before migration; never mutate a source checkpoint during migration. Historical save replay is tested, not a guarantee for arbitrary corrupted or untrusted DBs. A version number in a draft is not a published release: use the verified release tag when available.

The reference server-side `evercore.gateway.Gateway` accepts a configured binding of SHA-256 token digest to one world and observer/player role. It does not accept database paths from players, prevents world crossing and prohibits privileged operations; player actions are limited to the dedicated world's avatar. It is transport independent; the optional `evercore.gateway_https.make_https_server` provides loopback-only HTTPS with operator-supplied certificate/key, strict host and request validation, explicit query/action paths, and client certificate-chain validation exercised in the acceptance test. It does not provide public hosting, identity provisioning, multi-avatar shared worlds, or operational hardening. Use randomly generated tokens, distinct world files and trusted server-side bindings; do not treat SHA-256 as a password hash. A separate authenticated TLS gateway, secret rotation, process isolation, abuse monitoring, external review and recovery drills are required before public exposure.

## Compatibility and operations
- Support target: Python 3.11–3.13 on Linux, Windows and macOS, with standard-library-only runtime. Test before upgrading interpreter or SQLite.
- Godot 4 native adapter tested on 4.8; Unity and Unreal are source references until compilation and runtime acceptance on named versions.
- No engine binaries, model weights, credentials or generated databases are bundled.
- Report defects using the repo issue templates with minimal original scenario, seed and commands; do not share secrets or private data. Security findings via SECURITY.md.
- Stable local scope approved by the maintainer on 2026-12-22. Unity, Unreal and public hosting are explicitly experimental; their outstanding gates apply before promoting those features, not before releasing the local core. Do not tag v1.0 before its local gates pass.

## Acceptance matrix
- Core regressions, legacy journal replay, save/backup and stale revision: automated gates.
- Browser generation, visual editing, validation, responsive overflow, basic keyboard interaction and text escaping: CI smoke gate; broader accessibility review still needed.
- Real Ollama inference: mandatory local-scope smoke on the candidate; repeat on planner, narrator or release-version changes. Exact model/platform only.
- Unity/Unreal compilation and graphical acceptance: deferred experimental feature gates.
- Public production gateway/operational review: NOT approved. Reference authorization is not production multiplayer.

Run `python -m tools.gateway_tls_acceptance` with OpenSSL available for a disposable verified-certificate local test. The key and certificate are generated in a temporary directory and never committed. No public endpoint or certificate issuer is configured.
