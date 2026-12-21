# Scenario-specific mechanics (v0.8.1)

Previous Prompt-to-World versions interpreted the setting as lore but only simulated relief and patrol requests. Custom incident templates now drive real world events and requests. This is a bounded, data-driven mechanic authoring system, not an arbitrary game generator.

## Try an original dystopian scenario

    python -m evercore generate directorate.db --backend offline --prompt "An original dystopian nation with a wealthy central city surrounded by thirteen districts specializing in mining, manufacturing, agriculture, fishing and technology, forced labor, surveillance, restricted markets, civic resistance and annual public competitions" --adventure --trade --society --days 0
    python -m evercore studio directorate.db

Use a fresh database. Inspect **Scenario mechanics**, advance days, and inspect actual events, funded requests and outcomes. The offline compiler selects an original profile; it does not reproduce existing fictional worlds, characters, rules, visual assets, or specific arena designs. A central city surrounded by 13 districts is interpreted as 14 settlements; other explicit settlement/population counts are honored within existing bounds.

Each custom world embeds up to eight validated challenge templates. Offline profiles include dystopian, space, outbreak, campus, competition and urban. Other unrecognized themes fall back to classic simulation; the local Ollama planner can propose bounded custom templates. Use plan/export to preview and edit before simulation.

    python -m evercore plan --backend offline --prompt "A campus academy with 4 towns and students" --scenario-out campus.json
    python -m evercore init campus.db --scenario campus.json

## Template format

Example entry in scenario JSON `challenges`:

```json
{"key":"equipment","title":"Repair damaged equipment","trigger":"scheduled","interval":14,
 "difficulty":85,"reward":20,"approach":"skill","impact_stat":"energy","impact":8,
 "benefit_stat":"skill","benefit":5,"sector":"any"}
```

Keys are unique short ASCII IDs, titles 1–80 characters, interval 3–365 simulated days, difficulty 20–180, reward 1–500, impact 0–30 and benefit 1–30. The trigger is scheduled, low_food (below the rule-pack shortage threshold), low_health (an adult below 65), or low_treasury (below 200, and funds still available). Schedule phases depend on seed, settlement and template index. A matching incident chooses a local adult; the initial impact reduces health, energy, skill or reputation, bounded to valid stats. The incident then opens a funded request if the town can afford it. At most one active request per template/town. Eligible NPCs or a player avatar can claim it; existing time, travel, expiry, cancellation and escrow rules apply. Success uses skill, courage or social scoring, restores/increases the affected resident's specified stat, and pays the solver exactly once from escrow. Failure reduces solver energy and refunds escrow. All effects and their causes are recorded. The solver can be the affected resident. No arbitrary code, expressions, networking or plugin loading.

The optional sector is any, agriculture, mining, manufacturing, fishing, technology, commerce, services or mixed. A matching sector restricts incident eligibility; several sectors also alter the initial profession mix. The offline dystopian profile gives the first settlement a larger treasury and assigns rotating sectors. These are lightweight abstract differences, not commodity-specific production chains, policy enforcement, military control, or a functioning dictatorship.

## Limits

- A model can author combinations of existing triggers/effects, not wholly new executable mechanics. It must return strict, bounded data. Invalid drafts are rejected. Offline keyword profiles are not comprehensive natural-language interpretation.
- New custom prompts suppress drought and road raids unless explicitly relevant, and suppress default relief unless requested as food relief/convoy. Existing background food, work, health, time and demographic simulation remain. Food shortages mentioned in lore do not automatically become distinct rationing or industrial economy systems.
- A competition-themed template is a scheduled abstract challenge, not actual lethal contests, elimination tournaments, an arena, or combat with named characters. Civic and market incidents are abstract resident impacts and requests, not persistent political organizations or covert movement.
- Existing saves require no migration; challenge scenarios use schema 7 and existing quest records; old saves retain the original rules. To change a scenario create a new world, not edit the existing database.
- Living Narratives and Studio observe custom incidents using actual causal evidence. Model output remains non-executable; local AI inference itself requires the user's installed model.
