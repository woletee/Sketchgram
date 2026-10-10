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

Two fuller specs live in [`examples/`](examples/): a stage-1 conditional VAE, and a UNIT-style VAE. The PNGs next to them are what those specs draw.

`sketchgram.json_schema()` is the JSON Schema for the spec. It is also checked in at `src/sketchgram/diagram.schema.json`.

## Fonts

Virgil is Excalidraw's hand-drawn face. The copy here is the official SIL OFL 1.1 release from [excalidraw/virgil](https://github.com/excalidraw/virgil): `Virgil.woff2` plus its `LICENSE.md` (reserved name Virgil). Glyphs Virgil does not have, arrows among them, fall back per character to Mali Regular, also OFL, from [cadsondemak/Mali](https://github.com/cadsondemak/Mali). Both licence files sit next to the fonts in `src/sketchgram/fonts/`.

## Licence

The code is MIT. The fonts stay under the OFL.
