extends SceneTree
const Client = preload("res://host_client.gd")
func _initialize() -> void:
	call_deferred("run")
func run() -> void:
	var client := Client.new()
	root.add_child(client)
	client.port=int(OS.get_cmdline_user_args()[0])
	client.token=OS.get_environment("EVERCORE_HOST_TOKEN")
	var state: Dictionary=await client.query("status")
	if state.is_empty():printerr("Query failed");quit(1);return
	var result: Dictionary=await client.command(int(state.revision),"advance",{"days":1})
	if result.is_empty() or int(result.result.day)!=int(state.result.day)+1:printerr("Advance failed");quit(1);return
	print("GODOT NATIVE HOST PASS")
	quit()
