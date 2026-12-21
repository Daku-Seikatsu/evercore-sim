# Security

Preview, local single-user only. Do not deploy it as an internet-facing service.

Input validation: bounded scenario size/ranges; validated snapshot records; bounded IPC messages, supported operation allowlist and no arbitrary code; SQL parameter binding; report uses escaped data and textContent. Checksum is not authentication. SQLite files are not encrypted. Use OS access control and trusted local files. Use the consistent validated SQLite backup command and keep a separate copy before experimental runs; existing destinations cannot be overwritten. No encryption or off-device backup service is included. Use latest supported Python SQLite runtime. Do not commit DBs or secrets.

Auth/authz, rate limits, TLS, CSRF, backup encryption, tenant isolation, remote uploads, malicious mod sandbox and service credential management are out of scope because there is no network service or auth system. They are required before a hosted deployment. Report security issues privately using GitHub private vulnerability reporting if enabled; otherwise contact the maintainer without publishing exploit details. No production security certification is claimed.

Known limitations: history and complete snapshots grow, cap handling may interrupt a tick; reload last committed checkpoint after an exception. Do not pass untrusted SQLite files to privileged processes. No external dependency vulnerability scanner executed because runtime has no third-party Python packages; runtime and build-tool supply-chain checks still required.

Data-only rule packs are strictly bounded, reject unknown keys and executable payloads, and are embedded in saves. Observation pagination limits response and scan size. Verification remains local, not a security certification.

Prompt-to-World uses an optional client to a trusted loopback Ollama daemon only. Direct HTTP connection, fixed path, no redirects/proxies, no cloud model tags/URLs, no tool calls, strict JSON shape and numeric bounds, bounded prompt/response/draft/generation work and one validation retry. Offline mode never talks to AI. Local daemon configuration is outside Evercore's control; disable its cloud features for offline privacy. No guarantee against a compromised local process. Do not include personal data or secrets in descriptions. Prompt-generated text is untrusted data, not commands; exported scenario and plan files may contain user/model text. Actual model inference and daemon configuration were not tested here; loopback fixture integration was.
