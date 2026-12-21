# Changelog

## 0.3.0 — Prompt-to-World preview

- Describe a world using natural language and generate a validated scenario with a locally installed Ollama model.
- Strict structured-data schema, bounded loopback transport, model output validation, one retry, and explicit optional offline fallback.
- Deterministic offline keyword planner, exact supported population and settlement counts, rule preset selection, unsupported-mechanics disclosures.
- New `plan` and `generate` commands, scenario export, Python planning API, sample prompts and generated inspector.
- The deterministic simulation engine and save schema remain unchanged; no language model is needed after planning.

## 0.2.0 — rule packs, host observations and recovery

- Immutable data-only rule packs for climate, food economy, energy/social behavior, quest scheduling and demographics.
- Validated custom settings, Balanced defaults, Harsh Frontier and Peaceful Homestead examples.
- Save schema 2 supports schema-1 migration; genuine v0.1 fixture replayed to the same canonical state.
- Detached/paginated agent, quest and event observations and local JSONL client sample.
- Validated SQLite backups and non-destructive migrations, CLI inspection and scenario validation.
- Closed SQLite test connections explicitly to address first GitHub Windows CI failures.
- Tightened snapshot quest causality, assignment and outcome consistency checks.

## 0.1.0 — experimental preview

- Deterministic daily simulation, two causal quest lifecycles, economy, bounded memories and relationships, annual demography.
- SQLite snapshots with revision CAS and elapsed-time catch-up.
- CLI, local JSONL and validated host food transfer.
- Offline HTML world inspector, examples and automated tests.
