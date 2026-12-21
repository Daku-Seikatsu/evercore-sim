extends Node
## Reusable native host client; token is supplied by the application's trusted host.
var port: int = 8766
var token: String = ""
var last_error: String = ""

func query(op: String, fields: Dictionary = {}) -> Dictionary:
	var data := fields.duplicate()
	data["op"] = op
	return await request_api("/v1/query",data)

func command(revision: int, op: String, fields: Dictionary = {}) -> Dictionary:
	var data := fields.duplicate()
	data["op"] = op
	return await request_api("/v1/command",{"revision":revision,"command":data})

func request_api(path: String, data: Dictionary) -> Dictionary:
	if port < 1 or port > 65535 or token.length() < 32:
		last_error = "Invalid local host settings"
		return {}
	var req := HTTPRequest.new()
	req.timeout = 10
	req.max_redirects = 0
	req.body_size_limit = 16*1024*1024
	add_child(req)
	var err := req.request("http://127.0.0.1:%d%s" % [port,path],PackedStringArray(["Content-Type: application/json","Authorization: Bearer "+token]),HTTPClient.METHOD_POST,JSON.stringify(data))
	if err != OK:
		req.queue_free()
		last_error = "Connection failed"
		return {}
	var response: Array = await req.request_completed
	req.queue_free()
	if response[0] != HTTPRequest.RESULT_SUCCESS or response[1] != 200:
		last_error = "Host request rejected"
		return {}
	var result: Variant = JSON.parse_string(response[3].get_string_from_utf8())
	if not result is Dictionary or result.get("version") != 1:
		last_error = "Invalid response version"
		return {}
	last_error = ""
	return result
