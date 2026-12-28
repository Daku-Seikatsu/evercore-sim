# The Two Wells

An original two-settlement scenario built around unequal water access.
Deepwell starts larger, more fertile, and with 21 days of food; Shallowford
starts smaller, less fertile, and with 6 days of food. Droughts are frequent
(`drought_chance: 45`) and raids are rare (`raid_chance: 2`), so the pressure
to watch is food, not defence. The companion rule pack,
[`../rules/arid-wells.json`](../rules/arid-wells.json), stretches droughts to
10-26 days, enlarges warehouses, and makes relief quests pay more while
donors keep a larger reserve.

## Reproduce

```sh
python -m evercore validate-scenario examples/scenarios/two-wells.json --rules examples/rules/arid-wells.json
python -m evercore init two-wells.db --seed 20261227 --scenario examples/scenarios/two-wells.json --rules examples/rules/arid-wells.json
python -m evercore run two-wells.db --days 365
python -m evercore status two-wells.db
```

## Observed outcome (seed 20261227, 365 days)

- Population grew from 50 to 54 (Deepwell 34 to 37, Shallowford 16 to 17).
- Deepwell ended the year comfortable, with 1020 food and a treasury of 4528.
- Shallowford ended the year on the edge, with 16 food for 17 residents; its
  shortage-event counter reached 180, against 0 for Deepwell.
- Quests over the year: 17 completed, 6 cancelled, 3 expired, 1 still
  accepted at day 365.

The contrast is the point of the scenario: the same drought rules leave one
settlement accumulating a surplus while the other repeatedly falls into
shortage and depends on relief.
