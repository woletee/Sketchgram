# sketchgram

I got tired of dragging boxes around when I wanted a sketch of a model. sketchgram takes a short YAML spec and draws it in the loose, hand-drawn style I use for architecture notes.

![sketchgram, drawn from docs/overview.yaml](docs/overview.png)

That picture is [`docs/overview.yaml`](docs/overview.yaml), rendered by the library. Nothing in it was drawn by hand, and no model was asked to invent pixels. A spec and a seed decide the picture.

## Draw one

```python
from sketchgram import render, render_png

svg = render("diagram.yaml")          # a dict, a YAML string, or a path
render_png("diagram.yaml", "out.png")
```

PNG needs Cairo on the machine (`libcairo`), because rasterising goes through CairoSVG. The SVG already has the fonts embedded, so it looks the same on a machine that does not have them installed.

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

Same drawing, over stdio, so a client can ask for a picture. The server does not call a model. It is an optional extra:

```bash
pip install 'sketchgram[mcp]'
sketchgram-mcp
```

or, without installing it yourself:

```bash
uvx --from 'sketchgram[mcp]' sketchgram-mcp
```

The tools are `render_diagram` (YAML string or an object, png or svg), `validate_spec`, `list_styles`, and `get_spec_schema`.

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

`shrink` is how tall a block is next to the tallest bar in its row, so `0.8` is a little shorter. Inside a group the blocks sit in a row (or a column) and the arrows find a way around the boxes.

Colours are `teal`, `orange`, `purple`, `pink` and `gray`, from the `pastel` palette. Text sizes are `small`, `medium` and `large`. An arrow can name a block or a whole group. A `loss` note is the pink card. Set `style.seed` when you want a second run to land on the same wobble.

The specs in [`examples/`](examples/) are what the pictures below were drawn from. Two of them are the stage-1 studies (a conditional VAE, and a UNIT-style VAE). The others are smaller sketches of models I keep redrawing.

`sketchgram.json_schema()` is the JSON Schema for the spec. It is also checked in at `src/sketchgram/diagram.schema.json`.

## Gallery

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

## Fonts

Virgil is Excalidraw's hand-drawn face. The copy here is the official SIL OFL 1.1 release from [excalidraw/virgil](https://github.com/excalidraw/virgil): `Virgil.woff2` plus its `LICENSE.md` (reserved name Virgil). Glyphs Virgil does not have, arrows among them, fall back per character to Mali Regular, also OFL, from [cadsondemak/Mali](https://github.com/cadsondemak/Mali). Both licence files sit next to the fonts in `src/sketchgram/fonts/`.

## Licence

The code is MIT. The fonts stay under the OFL.
