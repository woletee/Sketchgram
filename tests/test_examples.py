"""The gallery specs, plus the layout fixes they depend on."""

import xml.etree.ElementTree as ET
from pathlib import Path

from pngdiff import assert_same_png
from sketchgram import render, render_png
from sketchgram.fonts import font_book
from sketchgram.layout import _label_bounds, _path_points, _seg_hits_rect, layout_diagram
from sketchgram.spec import load_spec

ROOT = Path(__file__).resolve().parents[1]

EXAMPLES = [
    (
        "vae.yaml",
        ["Variational autoencoder", "encoder", "decoder", "β · KL", "x hat"],
    ),
    (
        "unet.yaml",
        ["U-Net", "encoder", "decoder", "bottleneck", "skip"],
    ),
    (
        "transformer.yaml",
        ["Transformer", "encoder × N", "decoder × N", "memory", "cross-entropy"],
    ),
    (
        "diffusion.yaml",
        ["Diffusion pipeline", "text encoder", "U-Net", "noise loss", "x_0"],
    ),
    (
        "flowchart.yaml",
        ["When to ship a checkpoint", "good enough?", "not yet", "the dashed arrow is the loop"],
    ),
]


def test_every_example_renders_its_committed_png():
    for name, phrases in EXAMPLES:
        spec = ROOT / "examples" / name
        png_path = spec.with_suffix(".png")
        svg = render(spec)
        assert render(spec) == svg
        ET.fromstring(svg)
        for phrase in phrases:
            assert phrase in svg, phrase
        fresh = render_png(spec, scale=2)
        assert fresh.startswith(b"\x89PNG\r\n\x1a\n")
        assert_same_png(fresh, png_path.read_bytes(), name)
        problems = layout_problems(spec)
        assert problems == [], problems


def test_wide_captions_are_pushed_apart():
    spec = {
        "style": {"text_size": "medium", "seed": 1},
        "groups": [
            {
                "id": "g",
                "label": "row",
                "color": "teal",
                "blocks": [
                    {"id": "a", "label": "A", "sub": "shrink · hatch"},
                    {"id": "b", "label": "B", "sub": "fonts inside"},
                ],
            }
        ],
    }
    fonts = font_book()
    scene = layout_diagram(load_spec(spec), fonts)
    captions = [
        lab
        for box in scene.blocks
        for lab in box.labels
        if lab.text in {"shrink · hatch", "fonts inside"}
    ]
    assert len(captions) == 2
    left, right = sorted(
        (_label_bounds(lab, fonts, scene.primary) for lab in captions),
        key=lambda rect: rect[0],
    )
    assert left[2] < right[0]


def test_a_curve_does_not_cut_through_the_block_in_between():
    spec = {
        "style": {"text_size": "small", "seed": 2},
        "groups": [
            {"id": "a", "color": "teal", "blocks": [{"id": "a1", "kind": "card", "label": "A", "lines": ["start"]}]},
            {"id": "b", "color": "orange", "blocks": [{"id": "b1", "kind": "card", "label": "B", "lines": ["middle"]}]},
            {"id": "c", "color": "purple", "blocks": [{"id": "c1", "kind": "card", "label": "C", "lines": ["end"]}]},
        ],
        "arrows": [{"from": "a1", "to": "c1", "route": "curve", "label": "around"}],
    }
    scene = layout_diagram(load_spec(spec), font_book())
    middle = next(box for box in scene.blocks if box.id == "b1")
    pts = _path_points(scene.arrows[0].d)
    for start, end in zip(pts, pts[1:]):
        assert not _seg_hits_rect(start, end, middle, pad=2)


def layout_problems(spec) -> list[str]:
    """Labels that collide, and arrows that cut through some other box."""
    fonts = font_book()
    diagram = load_spec(spec)
    scene = layout_diagram(diagram, fonts)
    problems = []
    labels = []
    for lab in scene.labels:
        labels.append(("title", lab))
    for box in scene.frames + scene.blocks + scene.notes:
        for lab in box.labels:
            labels.append((box.id, lab))
    for arrow in scene.arrows:
        if arrow.label:
            labels.append((f"arrow:{arrow.label.text}", arrow.label))
    rects = [(owner, lab.text, _label_bounds(lab, fonts, scene.primary)) for owner, lab in labels]
    for i, (owner_a, text_a, rect_a) in enumerate(rects):
        for owner_b, text_b, rect_b in rects[i + 1 :]:
            if owner_a == owner_b:
                continue
            if _rects_hit(rect_a, rect_b, pad=1):
                problems.append(f"text {text_a!r} ({owner_a}) overlaps {text_b!r} ({owner_b})")
    bodies = [box for box in scene.blocks + scene.notes if box.kind != "text"]
    for arrow in scene.arrows:
        pts = _path_points(arrow.d)
        if len(pts) < 2:
            continue
        ends = {id(box) for box in bodies if _near(box, pts[0]) or _near(box, pts[-1])}
        seen = set()
        for start, end in zip(pts, pts[1:]):
            for box in bodies:
                if id(box) in ends or box.id in seen:
                    continue
                if _seg_hits_rect(start, end, box, pad=2):
                    seen.add(box.id)
                    name = arrow.label.text if arrow.label else "arrow"
                    problems.append(f"{name!r} passes through {box.id}")
    return problems


def _rects_hit(a, b, pad: float) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def _near(box, pt, pad: float = 14) -> bool:
    return box.x - pad <= pt[0] <= box.right + pad and box.y - pad <= pt[1] <= box.bottom + pad
