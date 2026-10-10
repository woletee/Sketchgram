# The MCP server

The server speaks stdio. A client sends a spec, and the server sends back a picture. It does not call a model. Drawing is the library, the same one the CLI uses.

It is an optional extra, so a plain install stays small:

```bash
pip install 'sketchgram[mcp]'
sketchgram-mcp
```

or, once the package is on an index you can install from:

```bash
uvx --from 'sketchgram[mcp]' sketchgram-mcp
```

This repo is not published that way yet. From a checkout, `python -m sketchgram.mcp_server` is the same process, after `pip install -e '.[mcp]'`. The plugin bundle's launcher is `plugin/bin/sketchgram-mcp`, which tries the installed package and then the checkout next to `plugin/`.

## Tools

`render_diagram`

| Argument | Default | What it does |
| --- | --- | --- |
| `spec` | required | A YAML string or an object. A path is not opened. |
| `format` | `png` | `png` comes back as image content. `svg` comes back as text. |
| `output_path` | none | Also write that file. The name has to end in `.png` or `.svg` to match `format`. `~` is expanded. The parent directory has to exist. |
| `scale` | `2` | PNG scale, greater than 0 and at most 16. SVG ignores it. |
| `seed` | none | Overrides `style.seed` for this draw. |

A bad spec is a tool error, and the message names the field.

`validate_spec` takes the same `spec`. It parses the spec and draws an SVG in memory, and it does not write a file. `{"ok": true}` means the picture can be drawn. `{"ok": false, "errors": ["groups.0.color: ..."]}` names the field, or the reason the draw failed. One line per problem.

`list_styles` takes nothing. It returns the pastel palette (hex fills and strokes), the fonts, the text sizes, and the block, arrow, and note options.

`get_spec_schema` takes nothing. It returns the JSON Schema and a short annotated YAML example.

## Claude Desktop

Paste this into `claude_desktop_config.json` (Settings → Developer → Edit Config). It assumes the package can be fetched by `uvx`. From this checkout, use the plugin instead, which is `docs/plugin.md`.

```json
{
  "mcpServers": {
    "sketchgram": {
      "command": "uvx",
      "args": ["--from", "sketchgram[mcp]", "sketchgram-mcp"]
    }
  }
}
```

## Cursor

Same block, in `~/.cursor/mcp.json` or the project's `.cursor/mcp.json`. The project-shaped file in this repo lives at `plugin/.cursor/mcp.json` and points at the checkout launcher. Cursor does not read that nested path on its own. Copy it to the repo `.cursor/mcp.json` if you want Cursor to start the server here.

```json
{
  "mcpServers": {
    "sketchgram": {
      "command": "uvx",
      "args": ["--from", "sketchgram[mcp]", "sketchgram-mcp"]
    }
  }
}
```

## Any other stdio client

```json
{
  "command": "uvx",
  "args": ["--from", "sketchgram[mcp]", "sketchgram-mcp"]
}
```

If the extra is already installed, `command` can be `sketchgram-mcp` and `args` can be empty.
