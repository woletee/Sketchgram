# MCP over stdio

A client starts `sketchgram-mcp` and asks it to check a spec and draw it. The server does not call a model.

## Sub-features

- `mcp-list` lists the four tools.
- `mcp-validate` checks `examples/vae.yaml` as text and returns `ok: true`.
- `mcp-render` returns an SVG for that same text.

## How to get to it (user POV)

- Run `sketchgram-mcp` and speak MCP over stdio.
- From this checkout, `python -m sketchgram.mcp_server` is the same server.
- Run `python3 .cursor/skills/verify-sketchgram/scripts/verify.py` to do the list, the validate, and the render in one process.

## Driving it with verify.py

Preconditions:

- `python3 .cursor/skills/verify-sketchgram/scripts/verify.py --doctor` prints `doctor ok`.
- The spec is the contents of `examples/vae.yaml`, not the path.

- **Drive the server.** Run `python3 .cursor/skills/verify-sketchgram/scripts/verify.py`. Exit code 0. The report contains `mcp stdio tools=get_spec_schema,list_styles,render_diagram,validate_spec`, `mcp validate examples/vae.yaml ok=true`, and `mcp render examples/vae.yaml svg=`.
- **Confirm the process ended.** After the script exits, no `sketchgram.mcp_server` child from that run is still alive. The script closes the client, and the client closes the server.

## Gotchas

- A one-line path string is not a spec. The tools refuse to open it.
- `output_path` has to end in `.svg` or `.png` to match `format`.
- `validate_spec` draws an SVG in memory. `ok: true` means the picture can be drawn, not only that the YAML parsed.
