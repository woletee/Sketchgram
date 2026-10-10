---
name: sketchgram
description: >
  Turn a PyTorch or JAX module, or a prose description of a model, into a
  sketchgram diagram. Use when asked to sketch an architecture, draw a model,
  or turn training code into a figure. Read the code, write a spec, validate
  it, render it, and fix the spec if the picture is wrong. Do not draw the
  pixels yourself.
---

# Sketch a model

The picture comes from a YAML spec. You write the spec. sketchgram draws it. Nothing in the drawing calls a model, and you should not call one either. If the picture is wrong, change the spec and render again.

## How to read the code

Read the module, or the paragraph the user wrote. Name only the pieces that are actually there. A `Conv2d` with `stride=2` is a downsample. A `+` of the block input is a skip. A loss that lives in the training step is a note, not a box, unless the user wants the loss drawn as its own stage.

Call `get_spec_schema` when a field is unclear. The response is the JSON Schema plus a short annotated example. `list_styles` is the legal palettes, fonts, text sizes, and block, arrow, and note options.

## What becomes a group, a block, an arrow, a note

- One group per stage that shares a colour. Encoder, bottleneck, decoder, head. `color` is `teal`, `orange`, `purple`, `pink`, or `gray`.
- One block per module worth seeing. `kind: bar` is a feature map. `shrink` is the bar height against a full bar, so a stride-2 conv is `0.7` or so, and the next one is shorter again. `width` can shrink with it. `kind: card` is a named module with a line of detail. `kind: latent` is a latent. `kind: input` and `kind: output` are the tensors at the ends. `kind: circle` is a plus or a gate.
- An arrow is data flow. `from` and `to` are block ids or group ids. A skip connection is an extra arrow from the earlier block to the later one. `route: curve` when a straight arrow would cut through the blocks in between. Label it `skip`.
- A loss is `kind: loss`. A short remark is `kind: note` or `kind: callout`.

Set `style.seed` to a fixed integer so a second render matches the first.

## Check, draw, look, repeat

1. `validate_spec` with the YAML string. `{"ok": true}` means the spec parsed and can be drawn. `{"ok": false, "errors": [...]}` names the field (`groups.0.color`, `arrows.0.to`) or the reason the draw failed. Fix those lines and validate again. Pass the YAML text, not a file path.
2. `render_diagram` with `format: png`. Look at the image. SVG is there if the user wants the source.
3. If a caption collides with a neighbour, or an arrow cuts a box, change the spec. `flow: column` stacks a tower. `row` and `col` put groups on a grid. `route: curve` bows a skip out of the way. Then render again.
4. Stop when the picture matches the code. Do not trace a replacement image.

`output_path` writes the file as well as returning it. The name has to end in `.png` or `.svg` to match `format`. `scale` is the PNG scale (2 unless you set it). `seed` overrides `style.seed` for that one call.

## Worked example: a PyTorch encoder

The module. The KL term is not a layer. It is a note.

```python
class Encoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.stem = nn.Conv2d(3, 64, 3, padding=1)
        self.down1 = nn.Conv2d(64, 128, 3, stride=2, padding=1)
        self.down2 = nn.Conv2d(128, 256, 3, stride=2, padding=1)
        self.mu = nn.Linear(256, 32)
        self.logvar = nn.Linear(256, 32)

    def forward(self, x):
        h = F.relu(self.stem(x))
        h = F.relu(self.down1(h))
        h = F.relu(self.down2(h))
        h = h.mean(dim=(2, 3))
        return self.mu(h), self.logvar(h)
```

The spec. `down1` and `down2` get a smaller `shrink` because the stride drops the map. `mu` and `logvar` are both latents, so both arrows leave `d2`. The same text is committed at `docs/from-pytorch.yaml`.

```yaml
# Worked example. A small PyTorch encoder, drawn from the module, not from memory.
title: a small encoder
style:
  palette: pastel
  font: virgil
  text_size: small
  seed: 3
groups:
  - id: inp
    frame: false
    row: 0
    col: 0
    valign: center
    blocks:
      - {id: x, kind: input, label: image, sub: "3·H·W"}
  - id: enc
    label: encoder
    sub: stride 2 shrinks the bar
    color: teal
    row: 0
    col: 1
    flow: column
    blocks:
      - {id: stem, label: stem, sub: "64", shrink: 1, width: 1.7}
      - {id: d1, label: down, sub: "128", shrink: 0.72, width: 1.3}
      - {id: d2, label: down, sub: "256", shrink: 0.48, width: 0.95}
  - id: lat
    label: latent
    color: purple
    row: 0
    col: 2
    valign: end
    blocks:
      - {id: mu, kind: latent, label: μ, lines: ["32"]}
      - {id: lv, kind: latent, label: "log σ²", lines: ["32"]}
arrows:
  - {from: x, to: stem}
  - {from: stem, to: d1}
  - {from: d1, to: d2}
  - {from: d2, to: mu}
  - {from: d2, to: lv}
notes:
  - kind: loss
    label: "β·KL"
    text: "on μ and log σ²"
    row: 1
    col: 0
    colspan: 3
    halign: center
```

## Worked example: a JAX residual block

Flax. The skip is the `h + x`, so it is an arrow around the two dense layers into a plus, not a third dense.

```python
class Residual(nn.Module):
    width: int

    @nn.compact
    def __call__(self, x):
        h = nn.Dense(self.width)(x)
        h = nn.relu(h)
        h = nn.Dense(self.width)(h)
        return nn.relu(h + x)
```

`route: curve` keeps that skip off the two cards. Committed at `docs/from-jax.yaml`.

```yaml
# Worked example. A Flax residual block. The curve is the skip around the two Denses.
title: residual block
style:
  palette: pastel
  font: virgil
  text_size: small
  seed: 5
groups:
  - id: src
    frame: false
    row: 0
    col: 0
    valign: center
    blocks:
      - {id: xin, kind: input, label: x, sub: width}
  - id: body
    label: residual
    color: orange
    row: 0
    col: 1
    blocks:
      - {id: d1, kind: card, label: Dense, lines: ["relu"]}
      - {id: d2, kind: card, label: Dense, lines: ["linear"]}
      - {id: add, kind: circle, label: "+"}
  - id: dst
    frame: false
    row: 0
    col: 2
    valign: center
    blocks:
      - {id: yout, kind: output, label: y, sub: width}
arrows:
  - {from: xin, to: d1}
  - {from: d1, to: d2}
  - {from: d2, to: add}
  - {from: xin, to: add, label: skip, route: curve}
  - {from: add, to: yout}
```

## Worked example: prose

The user said: an image goes through three conv stages, each one halves the map, then a linear head emits logits, and the loss is cross-entropy against the label.

There is no code to invent layers from. Three bars, a card, a loss note. Committed at `docs/from-prose.yaml`.

```yaml
# Worked example. The prose was "three conv stages that shrink, then a linear head."
title: classifier
style:
  palette: pastel
  font: virgil
  text_size: small
  seed: 2
groups:
  - id: data
    frame: false
    row: 0
    col: 0
    valign: center
    blocks:
      - {id: img, kind: input, label: image}
  - id: conv
    label: conv stages
    color: teal
    row: 0
    col: 1
    blocks:
      - {id: c1, label: conv, sub: H, shrink: 1, width: 1.5}
      - {id: c2, label: conv, sub: "H/2", shrink: 0.72, width: 1.2}
      - {id: c3, label: conv, sub: "H/4", shrink: 0.48, width: 0.9}
  - id: head
    label: head
    color: purple
    row: 0
    col: 2
    valign: center
    blocks:
      - {id: lin, kind: card, label: linear, lines: ["logits"]}
arrows:
  - {from: img, to: c1}
  - {from: c1, to: c2}
  - {from: c2, to: c3}
  - {from: c3, to: lin}
notes:
  - kind: loss
    label: cross-entropy
    text: against the label
    row: 1
    col: 0
    colspan: 3
    halign: center
```
