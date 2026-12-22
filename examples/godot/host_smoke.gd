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
	var stale: Dictionary=await client.command(int(state.revision),"advance",{"days":1})
	if not stale.is_empty():printerr("Stale command accepted");quit(1);return
	client.token=OS.get_environment("EVERCORE_HOST_READ_TOKEN")
	if not client.token.is_empty():
		var read: Dictionary=await client.query("status")
		if read.is_empty():printerr("Reader query failed");quit(1);return
		var denied: Dictionary=await client.command(int(read.revision),"advance",{"days":1})
		if not denied.is_empty():printerr("Reader command accepted");quit(1);return
	print("GODOT NATIVE HOST PASS")
	quit()
