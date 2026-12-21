# Unreal Engine integration reference

The native EVERCORE host API is JSON over authenticated loopback HTTP. Unreal projects can use the HTTP and Json modules. Add these modules to your project's Build.cs dependencies and issue POST requests via FHttpModule, with URL http://127.0.0.1:8766/v1/query, verb POST, Content-Type application/json, Authorization Bearer followed by the locally supplied token, and a JSON body such as {"op":"status"}. Parse the response and keep its revision. To advance, POST to /v1/command with {"revision":1,"command":{"op":"advance","days":1}} using the actual revision, not the example value. On 409, query again. Keep state-changing operations on a trusted host; do not embed the host token in a shipped game client.

This is an interoperability recipe, not a compiled Unreal plugin. Unreal Engine is not available in the local QA environment. Use the Python and Godot verified examples to validate the host independently.
