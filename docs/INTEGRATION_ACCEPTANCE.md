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
PR; do not submit tokens or private worlds. For v1.0 local scope, complete final CI, real Ollama smoke, package installation
and automated browser/accessibility checks before tagging. An independent
visual/accessibility review remains valuable; no WCAG conformance claim is made.
Unity/Unreal runtime checks and independent public-deployment review remain
mandatory before promoting those experimental features. A local reference
gateway is not approved for production hosting.

### Draft-branch real model CI

The optional Actual Ollama acceptance workflow runs only on changes to its
workflow, the model smoke tool, release version or planner/narrator source on the draft
development branch. It downloads the official Ollama v0.40.21 Linux release
into the ephemeral runner, verifies the published SHA-256, starts a loopback
daemon with cloud disabled, pulls the Qwen3 4B model, checks its model digest
prefix and runs the explicit real-inference acceptance command. No secrets,
user prompts, generated saves or model weights are committed. The workflow
has a 30-minute limit and no offline fallback. The displayed model digest
prefix is an identity check, not a full independently published checksum.

A green job verifies real inference on that runner, release and model; it does
not make any claim about the user's device or other models. A failed,
cancelled or unavailable job is not acceptance. Unity, Unreal and independent
security/visual checks remain separate gates.

### Disposable native-client fixture

After compilation, invoke a trusted Unity or Unreal smoke test executable
through the host fixture:

    python -m tools.native_acceptance --timeout 180 -- path-to-native-smoke-executable

The subprocess receives `EVERCORE_HOST_PORT`, `EVERCORE_HOST_TOKEN` and
`EVERCORE_HOST_READ_TOKEN` through its child process environment. If a
command-line port is needed, include the exact argument `@PORT@`, which the
fixture replaces with the actual ephemeral port. Do not log these credentials.
The client must query status, advance one day, reject stale and reader commands
and exit nonzero if any expected result fails. The fixture independently
requires exactly one mutation, the expected canonical world digest, revision 2,
day 1 and a validated backup. A no-op command returning zero cannot pass.

This helper launches only the explicitly supplied trusted local command; no
shell is used, and the disposable host never binds externally. It does not
prove that the supplied executable is Unity or Unreal, that it exercised all
client-side checks, or that a graphical test occurred. Record the actual
engine/build/version and the separate acceptance evidence. The Python fixture
self-test and Godot smoke establish fixture correctness, not native acceptance
for Unity or Unreal.
