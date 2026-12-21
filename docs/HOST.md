# Native game integration host (API v1 preview)

The native host is an optional authenticated loopback service, not a public multiplayer server. It offers a versioned JSON contract and a single authoritative writer. The browser Studio remains a separate application using snapshot databases. Core simulation remains deterministic, offline and free of third-party runtime dependencies.

## Start a local persistent world

```sh
python -m evercore init world.db --scenario examples/scenarios/orbital-workshops.json
python -m evercore journal-init host.db world.db
```

The journal import creates a new database and preserves the source. Set a random secret environment variable (PowerShell):

```powershell
$env:EVERCORE_HOST_TOKEN = python -c "import secrets; print(secrets.token_hex(32))"
python -m evercore host host.db --seconds-per-day 5 --backup-dir backups
```

Or Bash:

```sh
export EVERCORE_HOST_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m evercore host host.db --seconds-per-day 5 --backup-dir backups
```

Default port 8766, localhost only. Zero seconds-per-day (default) pauses autonomous ticks; manual requests still work. Positive interval advances even without game clients. The host stops background operations on errors and reports a generic error in health. Ctrl+C stops the process; restarting restores the latest committed state. Backups are optional (default interval 300 seconds); the running process retains up to 10 backups it created, does not delete older-run/user backups. Manage old backups and disk capacity. Manual backup: `python -m evercore journal-backup host.db recovered.db`.

Journal commits append a normalized allowlisted command plus a post-state digest; at the configurable checkpoint interval (default 32, max 128), a full validated snapshot is committed atomically and the old tail is removed. Restore validates checkpoint checksum, contiguous revision and each replay digest. This is a bounded recovery journal, not an immutable archival audit log. It reduces full-snapshot writes but still calculates full canonical digests, so CPU and load time may increase. No universal performance gain or power-loss certification claimed. Use the snapshot store where its measured tradeoff is preferable.

## Contract

All routes require Authorization: Bearer <your environment token>. Exact loopback Host is required; HTTP Origin is rejected (native trusted clients only). Requests <=8192 bytes with JSON content type, no redirects returned. Responses carry version 1 and a revision. No API to execute code, access files, call a model, or specify destinations. Use a fresh revision on mutations. 409 means refresh and retry only after re-evaluating intent; never blindly retry.

- GET /v1/health: day, revision, process uptime, committed command count, background error.
- POST /v1/query: read-only JSONL operations, including status, systems, agents, quests, events, explanations, story arcs, rumors and offline dialogue. Example {"op":"status"}.
- POST /v1/command: {"revision":1,"command":{"op":"advance","days":1}}; command supports advance (1–20), adventure_action, transfer_food, transfer_resource. These are trusted host interventions, not client-side authorization. Real revision required.

Python:
```python
import os
from evercore.client import HostClient
client = HostClient(os.environ["EVERCORE_HOST_TOKEN"])
state = client.query("status")
result = client.command(state["revision"], "advance", days=1)
print(result["result"]["day"])
```

Godot 4: copy [host_client.gd](../examples/godot/host_client.gd), set token and port in a trusted process, await query/command. Existing Studio demo remains compatible; native host smoke script uses a throwaway database and token. Unity: [EvercoreHostClient.cs](../examples/unity/EvercoreHostClient.cs) is an original UnityWebRequest coroutine reference; uncompiled in this environment. Unreal: [EvercoreHost](../examples/unreal/EvercoreHost/) plugin source scaffold, uncompiled; validate on your engine version, including redirect behavior. Do not distribute any privileged host token to untrusted clients. Roblox/Unity WebGL/browser direct host access is intentionally unsupported.

No remote networking, TLS, user accounts, authorization across players/worlds, hosted model calling, or service SLA. For real multiplayer, deploy an independently secured game server that owns the host token and validates authorized game actions, and perform a deployment security review. Public internet exposure is not permitted by this preview's threat model.

## Local access roles (development candidate)

Set the optional `EVERCORE_HOST_READ_TOKEN` to a distinct random alphanumeric token of 32–256 characters. It can call health and query but cannot command. The original token remains the writer. Both roles have separate bounded request budgets (120 authenticated requests per minute by default); embedding applications can set `requests_per_minute` in `make_server`. Re-query after HTTP 409; back off on 429. Unauthenticated traffic and malformed headers are rejected. This is not user identity, player-level authorization, tenant separation or protection against hostile local processes. Keep loopback-only. Never deliver writer credentials to a game client.
