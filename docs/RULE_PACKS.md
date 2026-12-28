# Declarative simulation rule packs (v0.2 preview)

Rule packs tune the same deterministic systems in different ways. They are data, not trusted or executable Python plugins. Unknown fields, wrong types (including booleans passed as integers), out-of-range values, oversized files and inconsistent thresholds are rejected. A pack is embedded in the snapshot at world creation. Do not mutate an established world's rules; create a new world to compare behavior.

## Quick start

```sh
python -m evercore validate-scenario examples/copper-vale.json --rules examples/rules/harsh-frontier.json
python -m evercore init frontier.db --rules examples/rules/harsh-frontier.json
python -m evercore run frontier.db --days 365
python -m evercore rules frontier.db
```

The CLI's `--rules` overrides an optional embedded `rules` object in the scenario. A missing pack uses Balanced defaults.

| Group | What authors can tune |
|---|---|
| Climate | Drought duration and yield loss, raid threat and food loss |
| Economy | Warehouse capacity, farm output, merchant income, health |
| Agents | Rest thresholds, energy costs, social cadence, affinity |
| Quests | Enable relief/patrol, rewards, deadlines, retry cadence, stock thresholds, qualification, scoring and failure |
| Demography | Birth-rate divisor, migration threshold, shortage-driven profession adaptation |

All groups are optional and unknown properties fail validation. The source of truth for exact limits and cross-field constraints is [rules.py](../evercore/rules.py). Use `evercore rules` against an initialized Balanced world to see every default. A rule pack must fit 32 KB; scenario files must fit 128 KB.

Example:
```json
{
  "name": "Harsh Winter",
  "climate": {"drought_min_days": 12, "drought_max_days": 20},
  "economy": {"warehouse_days": 18, "farm_base_yield": 3},
  "quests": {"duration_days": 3, "deadline_days": 12}
}
```

Drought and raid probabilities remain on the scenario itself. Settings are deliberately limited to existing systems. You cannot add a new job or new quest type through JSON yet. The pack format and API are preview, not stable v1.

## Data ownership and migration

Schema 1 saves contain implicit default settings; the schema-2 reader uses Balanced rules to restore them without changing the PRNG. Test fixtures contain an actual v0.1 save at day 45 and expected digest at day 90. A validated migration writes a **new** database and retains the saved time anchor. Existing saves are not overwritten by migration; normal run/watch/catch-up can update an existing save in place, so back up before opening an old world.

## Compare outcomes

The supplied Harsh Frontier and Peaceful Homestead packs are intentionally different, not objectively better or calibrated to realistic demographics. Reproduce a result using the same configuration, engine/runtime and seed. Report seed, days, rule pack and scenario when opening an issue.

### Salt Meadows: compare five and twenty days of storage

The original [Salt Meadows scenario](../examples/salt-meadows.json) has two
settlements with food for 20 days and disables drought and raids. Compare its
Balanced defaults with [Short Granaries](../examples/rules/short-granaries.json),
which changes only the warehouse limit to five days of food per resident.
From the repository root, use two new database paths and seed 42:

```sh
(
  set -e
  python -m evercore validate-scenario examples/salt-meadows.json
  python -m evercore validate-scenario examples/salt-meadows.json --rules examples/rules/short-granaries.json
  python -m evercore init balanced.db --scenario examples/salt-meadows.json --seed 42
  python -m evercore init short.db --scenario examples/salt-meadows.json --seed 42 --rules examples/rules/short-granaries.json
  python -m evercore run balanced.db --days 1
  python -m evercore run short.db --days 1
  python -m evercore status balanced.db
  python -m evercore status short.db
  python -m evercore run balanced.db --days 44
  python -m evercore run short.db --days 44
  python -m evercore status balanced.db
  python -m evercore status short.db
)
```

If either database could not be created, choose fresh paths before rerunning
the example. The subshell stops at the failed command.

In repeated runs, the food stocks were:

| Day | Balanced (Brinewick, Reed Loft) | Short Granaries (Brinewick, Reed Loft) |
|---|---:|---:|
| 0 | 200, 300 | 200, 300 |
| 1 | 190, 285 | 40, 60 |
| 45 | 180, 270 | 30, 45 |

Both worlds start with the same stocks. During the work-and-feed phase, the
engine caps food before residents consume it. The five-day limit therefore
leaves smaller reserves after the first day and at the final checkpoint. Both
populations stayed at 10 and 15 on day 45. These are measurements for this seed
and scenario, not general predictions. Do not commit the generated databases.
