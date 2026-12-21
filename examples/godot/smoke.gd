extends SceneTree
## Run against a newly generated adventure world; this mutates that test world.
const Client = preload("res://evercore_client.gd")
func _initialize() -> void:
	call_deferred("run")
func fail(message: String) -> void:
	printerr(message)
	quit(1)
func run() -> void:
	var client := Client.new()
	root.add_child(client)
	var args := OS.get_cmdline_user_args()
	var port := int(args[0]) if args.size() else 8765
	if not await client.connect_studio(port):
		fail("Godot connection failed"); return
	var initial: Dictionary = await client.call_api("state")
	if initial.is_empty() or not initial.adventure.enabled or initial.adventure.player != null:
		fail("Expected fresh adventure world"); return
	var joined: Dictionary = await client.action(int(initial.revision),{"action":"join","actor":1})
	if joined.is_empty() or joined.adventure.player.actor != 1:
		fail("Join failed: "+client.last_error); return
	var travel: Dictionary = await client.action(int(joined.revision),{"action":"travel","town":2})
	if travel.is_empty() or travel.adventure.player.journey.target != 2:
		fail("Travel failed"); return
	var arrived: Dictionary = await client.call_api("step",{"days":20})
	if arrived.is_empty() or arrived.adventure.player.location != 2:
		fail("Arrival failed"); return
	print("GODOT SDK PASS: authenticated connection, join, travel, advance, arrival")
	quit()
