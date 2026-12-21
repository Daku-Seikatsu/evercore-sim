# Living Adventures (v0.7 preview)

One persistent playable resident lives alongside the same autonomous NPCs. No model is consulted during play. You may observe indefinitely without joining. This is a simulation reference implementation, not a real-time action RPG.

## Try it

From the repository root:

    python -m evercore studio adventure.db

Use a fresh database path, leave Living Adventures checked, and generate a world with the offline or local Ollama planner. Pause, inspect a resident to find an ID, and join an adult who is not already assigned to a journey or quest. Join itself does not consume the day's action. Controls appear in the Living Adventures panel and the avatar is displayed as a yellow dot. Advance days using Studio. The host continues when the browser closes if time is running.

Or generate an existing scenario directly:

    python -m evercore generate adventure.db --backend offline --prompt "Three settlements with 90 residents, dangerous roads and drought" --adventure --trade --society --days 0
    python -m evercore studio adventure.db

## Rules

- One command per simulated day after joining; an active journey or quest blocks other commands. Time progression and everyone else's work are independent. There is no player replacement or multiplayer.
- Travel uses the geography path and deterministic daily speed. Explore makes a round trip to a nearby landmark, records first discovery (if not already charted), and awards one relic per visited landmark. A relic or salvage is currently a collectible, not a crafting material.
- Avatar location is separate from residence/home. Population, employment, daily food and family accounting remain tied to the home settlement; travel suppresses work while in progress. This is a deliberate abstraction, not migration or a survival system.
- Rations cost 2 gold and one unit of local food stock; blade 35 gold; armor 30 gold. Gold is transferred to settlement treasury, no minted purchase money. Gear availability is abstract, one of each per avatar, toggled after purchase. Rest restores energy; rations restore health. There is no sale, crafting or durability system.
- Road encounters require an active existing raid threat. Skill, courage, world RNG and blade determine the outcome; armor reduces retreat damage. Success clears the road, raises reputation and awards salvage. Active patrol quests are withdrawn and escrow returned to the issuing treasury with a causal link. No free quest reward from fighting outside a contract.
- Local relief/patrol quests are actual existing requests. With an avatar present, newly issued requests stay open for their creation day. If not claimed, eligible NPCs can claim on later days. Claim requires an unassigned local quest, sufficient health/energy, and an available food donor for relief. Existing automatic quest execution, failure, expiration, cancellation, rewards and travel rules apply; no manual combat minigame is required. Player quest travel starts at avatar location. NPCs retain their ordinary behavior when nobody joins.
- Avatar cannot receive new autonomous contracts or expeditions. Inactive avatar otherwise participates in normal society. If deceased, no further commands are allowed.

## Host API

Python: `World.get_adventure()` and `World.adventure_action(command)`. JSONL: `{"op":"adventure"}` and `{"op":"adventure_action","command":{"action":"join","actor":1}}`. JSONL persistence follows existing host lifecycle; use Studio for immediate transaction-backed saves.

Studio `POST /api`: authenticated token and exact loopback Origin required. Use state revision as an optimistic-concurrency precondition, e.g. `{"op":"adventure_action","revision":1,"command":{"action":"travel","town":2}}`. Refresh state if stale. State exposes adventure player, inventory, journey, available quest IDs and causal event ID. Commands use exact field sets: join(actor), travel(town), explore, fight, buy(item), equip(item), use(item), rest, claim(quest). Invalid commands do not spend the day's action. Do not expose Studio to the public internet.

## Godot 4 client

1. Launch Studio and generate a new adventure-enabled world. Pause simulation.
2. Import `examples/godot/project.godot` in Godot 4 and press F6/F5 (main scene).
3. Set the Studio port (8765 by default), connect/refresh, join a resident and advance days. The demo visualizes town and NPC positions, including the player; its controls invoke the same Studio commands. Browser and Godot share one saved world.
4. Reuse `evercore_client.gd` in a Godot project, call `connect_studio(port)`, `call_api("state")`, then `action(int(state.revision), command)` or `call_api("step", {"days":1})`. Client uses typed asynchronous GDScript, loopback URL only, no disk token storage, request timeout and response cap. For auto-progress use Studio speed; refresh before commands.

Headless live smoke (on a fresh throwaway world, mutates it):

    godot --headless --path examples/godot --editor --import --quit
    godot --headless --path examples/godot --script smoke.gd -- 8765

The demo uses engine-native primitives and no third-party assets. Rendering and navigation are intentionally minimal, not a polished distributable game. No network multiplayer, remote authentication, 3D combat, path steering, unrestricted prompt-created quests, or real-time physics. Existing schema 1–5 saves are supported unchanged, and are not automatically converted to adventure worlds. New adventure worlds use schema 6 with validated optional society and trade records.
