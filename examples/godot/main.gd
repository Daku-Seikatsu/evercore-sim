extends Control
const Client = preload("res://evercore_client.gd")
var client: EvercoreClient
var state: Dictionary = {}
var info: Label
var port: SpinBox
var actor: SpinBox
var destination: OptionButton
var quests: OptionButton
var map: Control
var buttons: Array[Button] = []
var pending: bool = false

func _ready() -> void:
	client = Client.new()
	add_child(client)
	var root := VBoxContainer.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 18)
	add_child(root)
	var heading := Label.new()
	heading.text = "EVERCORE  /  LIVING ADVENTURES"
	heading.add_theme_font_size_override("font_size", 24)
	root.add_child(heading)
	var connection := HBoxContainer.new()
	root.add_child(connection)
	port = SpinBox.new()
	port.min_value = 1
	port.max_value = 65535
	port.value = 8765
	connection.add_child(port)
	add_button(connection, "Connect / refresh", connect_world)
	add_button(connection, "Advance day", step)
	info = Label.new()
	info.text = "Start Studio and generate an adventure-enabled world."
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	root.add_child(info)
	map = Control.new()
	map.custom_minimum_size = Vector2(620,300)
	map.size_flags_vertical = Control.SIZE_EXPAND_FILL
	map.draw.connect(draw_world)
	root.add_child(map)
	var row := HBoxContainer.new()
	root.add_child(row)
	actor = SpinBox.new()
	actor.min_value = 1
	actor.max_value = 200000
	row.add_child(actor)
	add_button(row, "Join resident #", func(): act({"action":"join","actor":int(actor.value)}))
	destination = OptionButton.new()
	row.add_child(destination)
	add_button(row, "Travel", func(): act({"action":"travel","town":destination.get_selected_id()}))
	quests = OptionButton.new()
	row.add_child(quests)
	add_button(row, "Claim quest", func(): act({"action":"claim","quest":quests.get_selected_id()}))
	var items := HFlowContainer.new()
	root.add_child(items)
	for command: String in ["explore","fight","rest"]:
		add_button(items, command.capitalize(), func(): act({"action":command}))
	for item: String in ["ration","blade","armor"]:
		add_button(items, "Buy "+item, func(): act({"action":"buy","item":item}))
	for item: String in ["blade","armor"]:
		add_button(items, "Toggle "+item, func(): act({"action":"equip","item":item}))
	add_button(items, "Use ration", func(): act({"action":"use","item":"ration"}))

func add_button(parent: Container, title: String, callback: Callable) -> void:
	var b := Button.new()
	b.text = title
	b.pressed.connect(callback)
	parent.add_child(b)
	buttons.append(b)

func lock(value: bool) -> void:
	pending = value
	for b in buttons:
		b.disabled = value

func connect_world() -> void:
	if pending: return
	lock(true)
	if await client.connect_studio(int(port.value)):
		var next: Dictionary = await client.call_api("state")
		update_state(next)
	else:
		info.text = "Could not connect. Start the Studio locally."
	lock(false)

func step() -> void:
	if pending: return
	lock(true)
	update_state(await client.call_api("step",{"days":1}))
	lock(false)

func act(command: Dictionary) -> void:
	if pending or not state.has("revision"): return
	lock(true)
	update_state(await client.action(int(state.revision),command))
	lock(false)

func update_state(next: Dictionary) -> void:
	if next.is_empty():
		info.text = client.last_error + " Refresh if the world changed."
		return
	state = next
	if not state.get("world") is Dictionary:
		info.text = "Generate an adventure world in Studio first."
		return
	var w: Dictionary = state.world
	var adv: Dictionary = state.get("adventure",{})
	var p: Variant = adv.get("player")
	destination.clear()
	quests.clear()
	for t: Dictionary in w.towns:
		if p == null or int(t.id) != int(p.location):
			destination.add_item(t.name,int(t.id))
	if p is Dictionary:
		info.text = "Day %d · %s · HP %d · Energy %d · Gold %d · Reputation %d\n%s\n%s" % [w.day,p.name,p.health,p.energy,p.gold,p.reputation,JSON.stringify(p.inventory),"Ready" if p.can_act else "Advance time / activity underway"]
		for q: Variant in p.available:
			quests.add_item("Quest #%d" % q,int(q))
	else:
		info.text = "Day %d · %s · Join an adult resident by ID." % [w.day,w.world]
	map.queue_redraw()

func draw_world() -> void:
	map.draw_rect(Rect2(Vector2.ZERO,map.size),Color("#263e36"))
	var g: Variant = state.get("geography")
	if not g is Dictionary: return
	var scale_factor := Vector2(map.size.x/float(g.width),map.size.y/float(g.height))
	for t: Dictionary in g.towns:
		var pos := Vector2(t.x,t.y)*scale_factor
		map.draw_circle(pos,6,Color("#c9b37e"))
		map.draw_string(ThemeDB.fallback_font,pos+Vector2(9,0),str(state.world.towns[int(t.id)-1].name))
	for a: Dictionary in g.agents:
		var pos := Vector2(a.x,a.y)*scale_factor
		var player: bool = str(a.activity).begins_with("player")
		map.draw_circle(pos,5 if player else 2,Color("#ffe65e") if player else Color("#8aac97"))
