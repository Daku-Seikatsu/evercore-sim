# Prompt-to-World (v0.3 preview)

Evercore is a headless simulation library, not a general-purpose game generator. Describe an original fictional setting; the planner outputs a bounded world specification. The existing deterministic engine then runs it, even if nobody plays.

## Local AI: Ollama

Install Ollama from its official site, download a model such as `qwen3:4b`, and ensure the local server is running. You can choose another installed, structured-output-capable model with `--model`.

For a strictly local setup, turn off Ollama cloud features according to the [official FAQ](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features). For example, set `OLLAMA_NO_CLOUD=1` and restart Ollama. On Windows PowerShell, after exiting the existing Ollama server/app:

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Leave that window running; open another terminal in the repository. If Ollama is already running with cloud disabled, you do not need to start a second server. Downloading a model requires internet once; inference with a locally installed model does not require an API key. Model download and actual inference speed depend on the user's hardware.

```powershell
ollama pull qwen3:4b
python -m evercore plan --prompt-file examples/prompts/five-kingdoms.txt --model qwen3:4b --scenario-out kingdoms.json
python -m evercore init kingdoms.db --scenario kingdoms.json --seed 42
python -m evercore run kingdoms.db --days 365
python -m evercore report kingdoms.db kingdoms.html
```

Or use `generate` to plan, initialize, simulate and save in one command. If the model fails or the server is unavailable, the default backend fails clearly and no database is created. Use `--backend auto` only if you want explicit keyword fallback. `--backend offline` never contacts Ollama. No model is automatically downloaded. Local HTTP port and timeout can be set using `--ollama-port` and `--timeout`.

## Supported interpretation

| Description | Actual simulation |
|---|---|
| "five kingdoms", "4 villages" | 2–32 settlements (kingdoms are labels, not political systems) |
| "2,000 inhabitants", "population of 250" | Exact initial population, 10–10,000 total, at least 5 per town |
| Drought, shortages, abundance, dangerous roads | Bounded food, drought, raid chances and rule packs |
| Farmers, merchants, guards, adventurers, artisans | Existing NPC professions, automatically assigned by core |
| Magic, ruins, monsters, factions, wars, space travel, player combat | Lore only; no new executable mechanics |

Simple digit and English-number hints are supported, not a full mathematical or multilingual parser. Use explicit `--settlements` and `--population` to resolve complicated or ambiguous numbers; counts mean **world totals**, not per-settlement populations. Offline mode uses limited keyword patterns and does not reliably interpret nuanced intent. The model returns a concise lore description and an unsupported-feature list; independent keyword detection covers common unavailable mechanics but is not exhaustive. Inspect the plan before committing. Lore is included in plan output, not saved in the world's canonical snapshot. Preserve the JSON plan separately if needed (do not publish private prompt material).

A request can select existing rule presets and bounded scenario values, not generate new code, game mechanics, custom quests, executable mods, dialogue, terrain or graphics. Only structured scenario data enters the core. The planner will not make unrestricted runtime calls.

## Python API

```python
from evercore import plan_world, WorldStore

plan = plan_world("A peaceful valley with four villages and 300 people",
                  seed=42, backend="offline")
print(plan.to_dict())
world = plan.create_world(days=365)
WorldStore("valley.db").create(world)
```

The output includes exact initial counts, scenario, seed, actual backend/model, implemented mechanics, warnings and unsupported features. The scenario can be exported and edited with the existing Scenario validation. Once generated, all `run`, `watch`, `catch-up`, `report` and host IPC operations are AI-free. A host must be running for continuous live simulation; catch-up processes elapsed time on restart. Identical validated scenario and seed reproduce simulation outcomes within tested runtime conditions. Ollama output itself is not guaranteed deterministic, so retain scenario JSON and seed.

## Data integrity and limits

The planner communicates only via HTTP to `127.0.0.1` on the specified port, posting JSON to `/api/chat` with a [structured output schema](https://docs.ollama.com/capabilities/structured-outputs). It sends the description to the local daemon; whether the daemon forwards data depends on its configuration, so disable cloud features when privacy matters. Cloud-tagged model names and URLs are rejected; no redirects, credential forwarding, proxy configuration, tools or code execution. A loopback service is not authenticated by this planner: only use a trusted local daemon.

Descriptions are capped at 8,000 UTF-8 bytes, responses at 128,000 bytes, draft JSON at 32,000 bytes, and initial simulation work at 10 million population-cap × days. Request socket timeouts are bounded to 1–300 seconds; invalid structured results can prompt one retry. Model encoding, schema validation, exact counts, known unsupported-feature labels and built-in rule ranges are checked before creating a world. Model-generated labels/lore are still untrusted text. No overwrite, no arbitrary code evaluation, no remote service exposure.

**Verification limitation:** tests exercise the real HTTP client with a loopback Ollama-compatible fixture, malformed results, retries, bounds and explicit fallback. Offline generation, persistence and replay are tested end-to-end. No Ollama installation or actual model weights were available in the development environment; real inference with a user's installed model remains an independent acceptance step.
