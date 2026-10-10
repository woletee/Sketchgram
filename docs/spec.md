# The spec

A diagram is one mapping. The library loads it from a dict, a YAML or JSON string, or a path to either. The MCP tools take a dict or a YAML string and do not open a path. Unknown fields are rejected. `sketchgram.json_schema()` is the JSON Schema (draft 2020-12). The same document is checked in at `src/sketchgram/diagram.schema.json`, and `sketchgram --schema` prints it.

Ids match `^[A-Za-z_][A-Za-z0-9_-]*$`. An id can belong to only one group, block, or note. An arrow `from` or `to`, and a note `attach`, have to name an id that exists. `from` and `to` have to be different ids.

The loader does not apply YAML 1.1's extra types. `title: no` stays the word no. `seed: 010` is 10, not octal 8. `gap: 1:30` is not a number.

Colours on groups are `teal`, `orange`, `purple`, `pink`, and `gray`, from the `pastel` palette. Where a field also accepts a hex colour, it is `#` plus six hex digits. Arrow colour and a couple of note colours also accept a palette name.

## Diagram

| Field | Default | What it does |
| --- | --- | --- |
| `title` | none | Large title at the top left. |
| `subtitle` | none | A quieter line on the same baseline, after the title. |
| `badge` | none | A small tilted chip at the top right. |
| `star` | `false` | A star after the title. It is only drawn when `title` is set. |
| `style` | see below | Palette, font, text size, seed, background. |
| `groups` | `[]` | The framed stages. |
| `arrows` | `[]` | Arrows between ids. |
| `notes` | `[]` | Losses, remarks, legends, callouts. |

## style

| Field | Default | What it does |
| --- | --- | --- |
| `palette` | `pastel` | The only palette. Five named colours. |
| `font` | `virgil` | `virgil` or `mali`. Glyphs Virgil does not have fall back to Mali per character. |
| `text_size` | `medium` | `small`, `medium`, or `large`. It scales the whole figure. |
| `seed` | `1` | The wobble. The same spec and seed draw the same picture. |
| `background` | `#ffffff` | Page colour, `#` plus six hex digits. |

## groups

Groups sit on a grid. If you set no `row` or `col` anywhere, the groups go in one row, in the order you wrote them, and notes sit in a row underneath. One note spans that row and is centred. Once any group or note sets a cell, you are placing things yourself. An item with neither `row` nor `col` drops onto the next free row. If you set only one of `row` or `col`, the other is 0. Two items that land on the same cell draw on top of each other.

| Field | Default | What it does |
| --- | --- | --- |
| `id` | required | Arrow target for the whole stage. |
| `label` | `""` | Title inside the frame. |
| `sub` | none | Second line under the label. |
| `color` | `gray` | `teal`, `orange`, `purple`, `pink`, `gray`. |
| `blocks` | `[]` | The blocks inside the frame. |
| `dashed` | `false` | Dashed frame. Blocks inherit it unless they set their own `dashed`. |
| `frame` | `true` | `false` hides the box and the label. Useful for a lone input. |
| `caption` | none | Small lines at the bottom of the frame. |
| `sub_style` | `muted` | `muted` keeps `sub` quiet. `title` draws it as a second heading. |
| `flow` | `row` | `row` or `column`. How the blocks sit inside the group. |
| `row`, `col` | none | Grid cell, from 0 to 64. |
| `colspan`, `rowspan` | `1` | How many cells the group covers. At least 1 and at most 32. |
| `halign` | `start` | `start`, `center`, or `end` inside the cell. |
| `valign` | none | `start`, `center`, or `end`. Unset means `center`, or `start` when `rowspan` is more than 1. |
| `fill_cell` | `false` | Stretch the frame to the cell width. |
| `gap` | none | Space between blocks, in pixels. Unset uses the row gap, or the column gap when `flow` is `column`. Greater than 0 and at most 200. |

## blocks

| Field | Default | What it does |
| --- | --- | --- |
| `id` | required | What arrows point at. |
| `label` | `""` | Name on the block. Bars draw it above. Panels draw it inside. |
| `sub` | none | Caption under a bar, or the small lines inside an input or output. |
| `lines` | `[]` | Extra lines. A string, or an object (see below). Used by `card`, `panel`, and `latent`. |
| `shrink` | `1` | Bar height against a full bar. Greater than 0 and at most 4. A downsample is less than 1. Other kinds ignore it. |
| `kind` | `bar` | `bar`, `card`, `panel`, `input`, `latent`, `output`, `circle`. |
| `hatch` | none | Bars are hatched unless this is `false`. Other kinds do not hatch. |
| `dashed` | none | `circle` and `input` stay solid unless you set `true`. Every other kind inherits the group's `dashed`. |
| `width` | none | Width multiplier, greater than 0 and at most 8. Unset is the same as 1. |

`kind` picks the shape:

- `bar` is a hatched bar. `shrink` is how tall it is.
- `card` puts the label above the box and `lines` inside.
- `panel` is a washed box with the label and the lines inside.
- `input` is a gray chip.
- `latent` is a white box with a heavy stroke.
- `output` is a white chip.
- `circle` is a small circle. The label defaults to `+` when you leave it empty.

A line object, when you need weight or colour:

| Field | Default | What it does |
| --- | --- | --- |
| `text` | required | The line. |
| `weight` | `normal` | `normal` or `bold`. |
| `size` | none | `small`, `text`, or `name`. Unset uses the kind's usual size. |
| `fill` | none | `dark`, `muted`, `warn`, `ink`, a palette colour, or `#hex`. |

## arrows

The YAML key is `from`. Errors name it `from`, too.

| Field | Default | What it does |
| --- | --- | --- |
| `from` | required | Id the arrow leaves. It cannot be the same id as `to`. |
| `to` | required | Id the arrow arrives at. |
| `label` | none | Short label near the middle. |
| `dashed` | `false` | Dashed shaft. |
| `color` | none | A palette name or `#hex`. Unset uses the source block's stroke. |
| `route` | `auto` | `auto`, `straight`, `orthogonal`, or `curve`. |
| `head` | `true` | `false` leaves the head off. |
| `sw` | none | Stroke width, greater than 0 and at most 8. Unset is 2.2 with a head and 1.6 without. |

`auto` is a straight line when the ports already line up, and an elbow otherwise. `straight` elbows only if a box is in the way. `orthogonal` is an elbow through the gaps. `curve` keeps a curve when the path is clear, and bows aside if it would cut a box.

## notes

| Field | Default | What it does |
| --- | --- | --- |
| `id` | none | Set it if an arrow should be able to point at the note. |
| `kind` | `note` | `loss`, `note`, `legend`, or `callout`. |
| `label` | none | The heading. |
| `text` | none | Body text. Long text wraps into lines. |
| `lines` | `[]` | Same line objects as blocks. |
| `items` | `[]` | `{label, text}` rows. Legends use these. |
| `footer` | none | A last line. A legend draws it. Other kinds keep the field and do not draw it. |
| `footer_color` | none | Palette colour, `#hex`, or `warn`. |
| `key` | `[]` | Colour chips. Each item is `{label, color, dashed}`. `color` defaults to `gray`, `dashed` to `false`. |
| `color` | none | Palette colour. A loss with no colour is pink. Anything else with no colour is gray. |
| `attach` | none | Stick the note to this id, instead of giving it a grid cell. |
| `place` | `above` | `above`, `below`, `left`, or `right`. Used with `attach`. |
| `shape` | `auto` | `auto`, `card`, `pill`, `text`, `circle`, or `output`. |
| `dashed` | `false` | Dashed outline. |
| `row`, `col` | none | Grid cell, same rules as groups, from 0 to 64. |
| `colspan`, `rowspan` | `1` | How many cells. At least 1 and at most 32. |
| `halign` | `start` | `start`, `center`, or `end`. |
| `valign` | none | Same default as a group. |
| `fill_cell` | `false` | Stretch to the cell. |
| `tone` | `normal` | `normal` or `warn`. |

`shape: auto` follows the kind. A callout is plain text. A legend is the dashed panel. A loss that is attached and has no body becomes a pill. Everything else is a card.

A note cannot set `attach` and a grid cell. It cannot attach to itself. `attach` has to name an id that exists.

`kind: loss` is the pink card I use for a loss term. `kind: callout` is text with no box. `kind: legend` is the dashed panel with `items` and a `key`.
