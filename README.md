# sketchgram

[![PyPI](https://img.shields.io/pypi/v/sketchgram)](https://pypi.org/project/sketchgram/)
[![Python](https://img.shields.io/pypi/pyversions/sketchgram)](https://pypi.org/project/sketchgram/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Tests](https://github.com/woletee/Sketchgram/actions/workflows/test.yml/badge.svg)](https://github.com/woletee/Sketchgram/actions/workflows/test.yml)

sketchgram takes a short YAML spec and draws it in the loose, hand-drawn style I use for architecture notes.

![sketchgram, drawn from docs/overview.yaml](docs/overview.png)

That picture is [`docs/overview.yaml`](docs/overview.yaml), rendered by the library. Nothing in it was drawn by hand, and no model was asked to invent pixels. A spec and a seed decide the picture.

The same rule holds for the whole stack. The library lays the spec out and draws it. The CLI, the MCP server, and the plugin are three ways to hand it a spec. They sit on top of one pipeline:

![spec, then layout, then primitives, then SVG or PNG](docs/architecture.png)

[`docs/architecture.yaml`](docs/architecture.yaml). CLI, MCP, and the plugin ask. The library validates, places the groups, routes the arrows, and draws with Virgil and Mali. SVG and PNG come out the bottom.

## Playground

**Try it in the browser: <https://woletee.github.io/Sketchgram/>** — edit the YAML, watch the drawing follow, download SVG or PNG, share the spec as a link. The real renderer runs in the tab (Python via Pyodide); nothing you type leaves your browser. The link goes live with the first GitHub Pages deploy from `main`.

To preview it from a checkout:

```bash
python scripts/build_playground.py
python -m http.server --directory playground 8000
# open http://localhost:8000/
```

[`playground/README.md`](playground/README.md) has the details.

## Install

Python 3.10 or newer.

```bash
pip install sketchgram
```

That draws SVG, with the fonts embedded, so it looks the same on a machine that does not have them installed. PNG is an extra, because rasterising goes through CairoSVG and needs the Cairo system library:

```bash
pip install 'sketchgram[png]'
```

On macOS that is `brew install cairo` first; on Debian or Ubuntu, `sudo apt install libcairo2`. On Windows, install a Cairo runtime or stay with SVG.

The MCP server is an extra too (it carries the PNG extra, since it returns PNG by default). Install it when you want the server or the plugin:

```bash
pip install 'sketchgram[mcp]'
```

## Draw one

```python
from sketchgram import render, render_png

svg = render("diagram.yaml")          # a dict, a YAML string, or a path
render_png("diagram.yaml", "out.png")
```

## A spec

```yaml
title: Stage 1 VAE backbone
style: {palette: pastel, font: virgil, text_size: large}
groups:
  - id: enc
    label: MRI encoder
    color: teal
    blocks:
      - {id: e1, label: E1, sub: "96·128²", shrink: 0.8}
  - id: dec
    label: CT decoder
    color: purple
    blocks:
      - {id: d1, label: D1, sub: "48·256²"}
arrows:
  - {from: e1, to: dec, label: z}
notes:
  - {kind: loss, label: "β·KL", text: "keeps the latent smooth"}
```

`shrink` is how tall a bar is next to a full one, so `0.8` is a little shorter. Inside a group the blocks sit in a row (or a column) and the arrows find a way around the boxes.

Colours are `teal`, `orange`, `purple`, `pink` and `gray`, from the `pastel` palette. Text sizes are `small`, `medium` and `large`. An arrow can name a block or a whole group. A `loss` note is the pink card. Set `style.seed` when you want a second run to land on the same wobble.

Every field, with its default, is in [`docs/spec.md`](docs/spec.md). `sketchgram.json_schema()` is the JSON Schema. It is also checked in at `src/sketchgram/diagram.schema.json`.

## From the terminal

```bash
sketchgram diagram.yaml -o out.png
sketchgram diagram.yaml -o out.svg --seed 3
sketchgram diagram.yaml -o out.png --watch
sketchgram --schema
```

`-o` looks at the extension, so the same spec can land as an SVG or a PNG. `--seed` overrides the seed in the file for that one run. `--scale` is the PNG scale, 2 unless you say otherwise. `--watch` redraws when you save the file. `--schema` prints the JSON Schema.

If a field is wrong, the message names it. `groups.0.color` and `arrows.1.from` are easier to fix than a stack trace.

## From an MCP client

Same drawing, over stdio, so a client can ask for a picture. The server does not call a model.

```bash
pip install 'sketchgram[mcp]'
sketchgram-mcp
```

or, without installing anything first:

```bash
uvx --from 'sketchgram[mcp]' sketchgram-mcp
```

The tools are `render_diagram` (a YAML string or an object, png or svg), `validate_spec`, `list_styles`, and `get_spec_schema`. They do not open a path. [`docs/mcp.md`](docs/mcp.md) lists the arguments.

### Claude Desktop

Paste this into `claude_desktop_config.json` (Settings → Developer → Edit Config):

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

### Cursor

Same block, in `~/.cursor/mcp.json` or the project's `.cursor/mcp.json`:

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

### Any other stdio client

```json
{
  "command": "uvx",
  "args": ["--from", "sketchgram[mcp]", "sketchgram-mcp"]
}
```

If the extra is already installed, `command` can be `sketchgram-mcp` and `args` can be empty.

## The plugin

The last piece is for a client that should write the spec itself. `plugin/` carries a skill and the server. The skill reads a PyTorch or JAX module, or a paragraph, picks groups and blocks, uses `shrink` for a downsample and an arrow for a skip, puts a loss in a note, then calls `get_spec_schema`, `validate_spec`, and `render_diagram`. It looks at the picture and edits the spec. It does not draw a replacement.

[`docs/plugin.md`](docs/plugin.md) is the layout, the Claude Code manifest, and the Cursor files, including where I am sure of the format and where I am not. From this checkout, Claude Code loads it with:

```bash
claude --plugin-dir plugin
```

## Gallery

The specs in [`examples/`](examples/) are what the pictures below were drawn from. Two of them, not shown here, are the stage-1 studies (a conditional VAE, and a UNIT-style VAE). The others are smaller sketches of models I keep redrawing.

### Variational autoencoder

![Variational autoencoder](examples/vae.png)

[`examples/vae.yaml`](examples/vae.yaml)

### U-Net

![U-Net](examples/unet.png)

[`examples/unet.yaml`](examples/unet.yaml)

### Transformer

![Transformer](examples/transformer.png)

[`examples/transformer.yaml`](examples/transformer.yaml)

### Diffusion pipeline

![Diffusion pipeline](examples/diffusion.png)

[`examples/diffusion.yaml`](examples/diffusion.yaml)

### A flowchart

![When to ship a checkpoint](examples/flowchart.png)

[`examples/flowchart.yaml`](examples/flowchart.yaml)

## Development

From a checkout:

```bash
git clone https://github.com/woletee/Sketchgram.git
cd Sketchgram
pip install -e '.[dev]'
pytest
```

`[dev]` installs pytest and the MCP extra. PNG tests need the Cairo system library, as above. [CONTRIBUTING.md](CONTRIBUTING.md) has the rest.

## Fonts

Virgil is Excalidraw's hand-drawn face. The copy here is the official SIL OFL 1.1 release from [excalidraw/virgil](https://github.com/excalidraw/virgil): `Virgil.woff2` plus its `LICENSE.md` (reserved name Virgil). Glyphs Virgil does not have, arrows among them, fall back per character to Mali Regular, also OFL, from [cadsondemak/Mali](https://github.com/cadsondemak/Mali). Both licence files sit next to the fonts in `src/sketchgram/fonts/`.

## Licence

The code is MIT. The fonts stay under the OFL.

How I run the tests is in [CONTRIBUTING.md](CONTRIBUTING.md). What landed, and the order to merge it, is in [CHANGELOG.md](CHANGELOG.md).
