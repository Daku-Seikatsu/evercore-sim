# Native engine integration acceptance and production gates

The Unity and Unreal native reference adapters expose status and bounded advance helpers. Their source is not compiled here. Do not advertise engine compatibility before completing these checks in the actual target editor/version.

## Local acceptance
1. Create a disposable snapshot and journal using docs/HOST.md. Set distinct randomly generated writer and reader tokens in the host environment. Use the writer only in a trusted integration process.
2. Query status using each adapter; verify API version 1, day and revision. Record version, platform, engine build version, and test seed.
3. Advance one day using the fresh writer revision; verify day/revision advance exactly once. Replay the old revision and verify HTTP 409 and no mutation.
4. Reader queries succeed; reader command and incorrect credential are rejected with 403. Verify no token appears in logs or packaged client content.
5. Invalid port, empty payload, oversized payload and invalid token are rejected; timeouts and refused connections return errors without freezing the editor. Check HTTP redirect behavior on the engine platform (Unreal must not forward tokens or follow an unexpected redirect).
6. Restart host; verify revision, day and canonical digest. Restore an independently validated backup on a separate path.
7. Run headless and graphical tests on each supported target. Capture evidence; do not count this checklist as executed.

## Production gating

Do not expose the built-in localhost server externally. A production deployment requires a separate game-server gateway with server-side authorization and world ownership, validated actions instead of arbitrary host commands, TLS, credential rotation and secret storage, per-player rate and work limits, isolated processes/files and least privilege, monitoring and incident response, backup encryption and recovery drills, privacy review and dependency inventory. Design and verify the multi-tenant architecture and threat model before deployment; there is no production release approval.

## Browser acceptance

Run `python -m tools.studio_browser_smoke` in a test environment with Playwright and Chromium installed. Test-only dependencies are not included in the engine runtime. Confirm the visual editor at mobile and desktop sizes, keyboard navigation, validation error handling and no script execution from user-authored text. Run actual Ollama model acceptance separately on a local daemon.

### Actual Ollama acceptance command

With a local daemon running and a downloaded structured-output-capable model
(cloud features disabled), run from the repository root:

    python -m tools.ollama_acceptance --model qwen3:4b --timeout 120

The command requires two actual model plans with exact settlement/population
counts, deterministic continued replay, and real model-selected grounded dialogue
that does not mutate the world. It does not accept the automatic offline
fallback. Retain the JSON output and record the host OS and local daemon/model
version; a missing executable or failed request is not a pass. This is a
functional smoke, not an independent model quality or privacy audit.

### Release evidence

Use the exact candidate commit for every external acceptance check. Record
engine version and OS, concrete commands, results and failures in the issue or
PR; do not submit tokens or private worlds. The release gate remains blocked
until the actual Unity/Unreal runtime checks, Ollama smoke, complete final CI,
independent public-deployment review and broader visual/accessibility review are
complete. A local reference gateway is not approved for production hosting.
