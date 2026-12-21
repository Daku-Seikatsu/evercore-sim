extends Node
class_name EvercoreClient
## Typed, asynchronous loopback Studio client. No token persisted to disk.
var base_url: String = "http://127.0.0.1:8765"
var token: String = ""
var last_error: String = ""

func connect_studio(port: int = 8765) -> bool:
	if port < 1 or port > 65535:
		return false
	base_url = "http://127.0.0.1:%d" % port
	token = ""
	var response: Array = await send("/", HTTPClient.METHOD_GET, [], "")
	if response.size() != 4 or response[1] != 200:
		return false
	var regex := RegEx.new()
	regex.compile('name="studio-token" content="([A-Za-z0-9_-]+)"')
	var match_token := regex.search(response[3].get_string_from_utf8())
	if match_token == null:
		return false
	token = match_token.get_string(1)
	return true

func call_api(op: String, fields: Dictionary = {}) -> Dictionary:
	if token.is_empty():
		last_error = "Connect to Studio first."
		return {}
	var payload := fields.duplicate()
	payload["op"] = op
	var headers := PackedStringArray(["Content-Type: application/json", "Origin: "+base_url, "X-Studio-Token: "+token])
	var response: Array = await send("/api", HTTPClient.METHOD_POST, headers, JSON.stringify(payload))
	if response.size() != 4:
		return {}
	var decoded: Variant = JSON.parse_string(response[3].get_string_from_utf8())
	if response[1] != 200 or not decoded is Dictionary:
		last_error = "Studio rejected the request (%s)." % response[1]
		return {}
	last_error = ""
	return decoded

func action(revision: int, command: Dictionary) -> Dictionary:
	return await call_api("adventure_action", {"revision":revision, "command":command})

func send(path: String, method: HTTPClient.Method, headers: PackedStringArray, body: String) -> Array:
	var req := HTTPRequest.new()
	req.timeout = 10
	req.body_size_limit = 16*1024*1024
	req.max_redirects = 0
	add_child(req)
	var err := req.request(base_url+path, headers, method, body)
	if err != OK:
		req.queue_free()
		last_error = "Connection failed."
		return []
	var response: Array = await req.request_completed
	req.queue_free()
	if response[0] != HTTPRequest.RESULT_SUCCESS:
		last_error = "Studio unavailable. Start the local server."
		return []
	return response
