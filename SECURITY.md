# Security

Preview, local single-user only. Do not deploy it as an internet-facing service.

Input validation: bounded scenario size/ranges; validated snapshot records; bounded IPC messages, supported operation allowlist and no arbitrary code; SQL parameter binding; report uses escaped data and textContent. Checksum is not authentication. SQLite files are not encrypted. Use OS access control and trusted local files. Use the consistent validated SQLite backup command and keep a separate copy before experimental runs; existing destinations cannot be overwritten. No encryption or off-device backup service is included. Use latest supported Python SQLite runtime. Do not commit DBs or secrets.

Auth/authz, rate limits, TLS, CSRF, backup encryption, tenant isolation, remote uploads, malicious mod sandbox and service credential management are out of scope because there is no network service or auth system. They are required before a hosted deployment. Report security issues privately using GitHub private vulnerability reporting if enabled; otherwise contact the maintainer without publishing exploit details. No production security certification is claimed.

Known limitations: history and complete snapshots grow, cap handling may interrupt a tick; reload last committed checkpoint after an exception. Do not pass untrusted SQLite files to privileged processes. No external dependency vulnerability scanner executed because runtime has no third-party Python packages; runtime and build-tool supply-chain checks still required.

Data-only rule packs are strictly bounded, reject unknown keys and executable payloads, and are embedded in saves. Observation pagination limits response and scan size. Verification remains local, not a security certification.

Prompt-to-World uses an optional client to a trusted loopback Ollama daemon only. Direct HTTP connection, fixed path, no redirects/proxies, no cloud model tags/URLs, no tool calls, strict JSON shape and numeric bounds, bounded prompt/response/draft/generation work and one validation retry. Offline mode never talks to AI. Local daemon configuration is outside Evercore's control; disable its cloud features for offline privacy. No guarantee against a compromised local process. Do not include personal data or secrets in descriptions. Prompt-generated text is untrusted data, not commands; exported scenario and plan files may contain user/model text. Actual model inference and daemon configuration were not tested here; loopback fixture integration was.

v0.4 Studio is an optional loopback HTTP server, not a public web application. It binds 127.0.0.1 with exact Host validation, requires exact Origin and a randomly generated per-process token for every API request, has no CORS, restricts paths and operations, caps body size, rejects duplicate JSON keys and non-finite constants, and uses CSP and text-only DOM rendering. Local users/processes and the fixed database path are trusted; no authentication for multi-user use, TLS, public serving, upload or remote administration. SQLite CAS stops conflicting writers; state reloads after failed advances. No browser penetration test or network deployment certification.

v0.5 geography is bounded to a 48×32 grid, at most 32 towns, 31 active shipments and one expedition per town. Snapshot travel records are validated; map observations contain at most 1,000 prioritized resident markers plus a requested tracked resident. No arbitrary path input, script execution, external maps or remote services. Existing loopback controls remain in place.

v0.6 validates society feature flag, household founders and parentage, unique adult pair membership, council identity, election/policy event references and vote bounds on restore. Read-only society observations expose bounded town summaries and up to 100 child IDs per selected NPC, with existing local request/token/origin controls. Treasury grants transfer existing gold, not new currency. No new network service, scripts, private information or credential input.

### v0.7 avatar and Godot integration

The avatar API validates exact command fields, integer IDs, inventory/equipment bounds, availability, one action per simulated day and original quest escrow; no arbitrary code or file paths are accepted. Studio checks exact Origin/Host, ephemeral token and current revision before mutation, then persists through SQLite CAS. Rejected operations do not advance the world. Godot connects only to loopback and does not persist credentials or follow redirects. This remains a trusted-local-user system; a process running under that same user can access the local database and token. Do not use it as a remote or multiplayer server.

### v0.8 narrative adapter

Narrative requests are bounded, typed, read-only observations. Studio restricts model access to the existing validated loopback transport and fixed port, uses the existing exact Origin/Host/token checks, limits concurrent narration to one job and keeps only the latest result in memory. Structured model selections are validated against the actual supplied evidence set; arbitrary text, tools and extra fields are rejected. Output is rendered through textContent. Model requests occur only on explicit ollama/auto selection. Local fictional character facts and user-entered questions can reach the user-controlled daemon: choose offline to avoid this. Dialogue knowledge scope is not an authorization boundary. No production service approval.

v0.8.1 custom incident templates are data-only; strict bounded fields, allowlisted triggers/stat names, unique identifiers, safe sector names, existing reward escrow and snapshot linkage validation. No executable mods, model callbacks inside simulation, or arbitrary attribute selection. Model output goes through the same scenario validator. Event and workload caps remain in effect.

### v0.9 preview host

Native host binds loopback only, rejects Origin and unexpected Host, requires constant-time token comparison and typed bounded JSON, and separates read queries from trusted mutation commands. Mutations require revision CAS and deterministic replay; backup destinations are operator-chosen local paths and no API exposes file access. Journal digests detect accidental corruption, not malicious database rewrites. Tokens are process environment values, not logged or persisted; use a trusted server process, never a shipped untrusted game client. There is no user-level authz, HTTPS, remote deployment, multi-world isolation or distributed locking. Production multiplayer remains a NO-GO. Unity and Unreal source scaffolds require target-engine compile/security verification. Custom systems validate resource references, stock bounds, role bindings, unique faction membership and objective links; no code execution.

### Development candidate hardening

Optional read-only credential, per-role bounded authenticated request budget, duplicate Host/Authorization/Content-Type/Content-Length rejection, no transfer encodings, complete bounded request read and capped JSON response. Scope remains one trusted local world. The reader can observe fictional world state; not a privacy/tenant boundary. Use distinct random credentials and OS file permissions. The default authenticated limit is 120 requests per role per minute, and is not a network DDoS defense. Internet exposure remains prohibited.

### v1 release candidate
Transport-independent gateway authorization binds a hashed high-entropy token to exactly one configured world; separate storage paths are enforced, observers cannot mutate, and dedicated players can only issue avatar actions. Rate budgets are bounded per principal. This is application logic for an independently trusted server, not a public service or a general authentication provider. No TLS termination, account lifecycle, external deployment, or shared-player authorization is certified. Terminal stop and political commands are validated and journaled; opt-in political events are replay-checked.

The optional HTTPS gateway reference accepts operator-provided certificate/key, binds only 127.0.0.1, requires TLS 1.2 or higher, rejects unexpected Host or Origin and duplicate/security-sensitive headers, has bounded JSON bodies/responses and per-principal limits. The ephemeral-certificate acceptance script verifies these paths locally. It is not internet hardened (connection-level denial of service, account lifecycle, deployment isolation and operational review remain outstanding).

Gateway configuration rejects storage aliases, including hard links when the
filesystem supplies stable file identifiers. Operators must also prohibit
post-configuration database replacement, use isolated directories and processes,
and protect backup files; startup alias validation is not OS-level isolation.
