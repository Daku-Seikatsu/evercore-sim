# Security

Preview, local single-user only. Do not deploy it as an internet-facing service.

Input validation: bounded scenario size/ranges; validated snapshot records; bounded IPC messages, supported operation allowlist and no arbitrary code; SQL parameter binding; report uses escaped data and textContent. Checksum is not authentication. SQLite files are not encrypted. Use OS access control and trusted local files. Back up an offline copy of the DB before experimental runs; do not overwrite previous snapshots. Use latest supported Python SQLite runtime. Do not commit DBs or secrets.

Auth/authz, rate limits, TLS, CSRF, backup encryption, tenant isolation, remote uploads, malicious mod sandbox and service credential management are out of scope because there is no network service or auth system. They are required before a hosted deployment. Report security issues privately using GitHub private vulnerability reporting if enabled; otherwise contact the maintainer without publishing exploit details. No production security certification is claimed.

Known limitations: history and complete snapshots grow, cap handling may interrupt a tick; reload last committed checkpoint after an exception. Do not pass untrusted SQLite files to privileged processes. No external dependency vulnerability scanner executed because runtime has no third-party Python packages; runtime and build-tool supply-chain checks still required.
