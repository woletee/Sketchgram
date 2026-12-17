"""Long captions wrap and stay on the page instead of clipping at an edge."""

from sketchgram import render
from sketchgram.fonts import font_book
from sketchgram.layout import _label_bounds, layout_diagram
from sketchgram.spec import load_spec

LONG_BAR = """
title: "A very long architecture title that may overflow the page"
groups:
  - id: a
    label: "Extremely long encoder group label"
    blocks:
      - {id: a1, label: "Convolutional block with a very long name", sub: "β · KL · 96·128²"}
"""

KITCHEN_SINK = """
title: "A very long title for a diagram with many long labels everywhere"
subtitle: "and a rather long subtitle to go with it"
badge: "a very long badge label"
groups:
  - id: g1
    label: "An extremely long group label that keeps going"
    sub: "with an equally long group subtitle underneath it"
    caption: "a long caption line under the group frame here"
    blocks:
      - {id: b1, label: "Convolutional block with a very long name", sub: "β · KL · 96·128² and more text"}
      - {id: c1, kind: card, label: "A card with a very long label above it", lines: ["a long line inside the card box"], sub: "a long sub under the card"}
      - {id: p1, kind: panel, label: "Panel with a very long heading", lines: ["panel line that is quite long too"]}
      - {id: i1, kind: input, label: "Input with a long label", sub: "input sub that is long"}
      - {id: l1, kind: latent, label: "Latent with a long label", lines: ["z"], sub: "a very long sub under the latent box here"}
      - {id: o1, kind: output, label: "Output with a long label", sub: "output sub that is long"}
  - id: g2
    label: second
    blocks:
      - {id: b2, label: "Another block with a long label", sub: "another long sub caption"}
arrows:
  - {from: b1, to: b2, label: "a very long arrow label that spans the gap"}
notes:
  - {kind: loss, label: "A loss note with a long label", text: "and a long explanation of the loss term"}
  - {kind: callout, label: "A callout with a long label", text: "callout text that is long"}
"""

COLUMN = """
groups:
  - id: g
    flow: column
    blocks:
      - {id: a, label: "First very long block label in a column", sub: "first long sub"}
      - {id: b, label: "Second very long block label in a column", sub: "second long sub"}
"""

SINGLE_WORD = """
groups:
  - id: g
    blocks:
      - {id: a, label: "Supercalifragilisticexpialidociouslongword", sub: "Antidisestablishmentarianism"}
"""


def _clipped(spec: str) -> list[str]:
    fonts = font_book()
    scene = layout_diagram(load_spec(spec), fonts)
    labels = list(scene.labels)
    labels += [label for box in scene.frames + scene.blocks + scene.notes for label in box.labels]
    labels += [arrow.label for arrow in scene.arrows if arrow.label]
    if scene.badge:
        labels += scene.badge.labels
    clipped = []
    for label in labels:
        x1, y1, x2, y2 = _label_bounds(label, fonts, scene.primary)
        if x1 < -0.5 or y1 < -0.5 or x2 > scene.width + 0.5 or y2 > scene.height + 0.5:
            clipped.append(label.text)
    return clipped


def test_a_long_bar_label_wraps_instead_of_clipping():
    svg = render(LONG_BAR)
    # The label is drawn as wrapped lines, not one clipped line.
    assert "Convolutional block with a very" in svg
    assert "long name" in svg
    assert "Convolutional block with a very long name" not in svg
    assert _clipped(LONG_BAR) == []


def test_long_labels_of_every_kind_stay_on_the_page():
    for spec in (KITCHEN_SINK, COLUMN, SINGLE_WORD):
        assert _clipped(spec) == []
