"""SVG and PNG rendering, determinism, and the bundled OFL fonts."""

import os
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from sketchgram import render, render_png
from sketchgram.spec import load_spec
from sketchgram.draw import Draw
from sketchgram.fonts import FONT_DIR, MALI_FAMILY, VIRGIL_FAMILY, font_book
from sketchgram.layout import layout_diagram


TINY = {
    "title": "hello →",
    "style": {"palette": "pastel", "font": "virgil", "text_size": "medium", "seed": 3},
    "groups": [
        {
            "id": "g",
            "label": "encoder",
            "color": "teal",
            "blocks": [
                {"id": "a", "label": "μ", "sub": "8·16²", "shrink": 0.6},
                {"id": "b", "label": "E", "sub": "4·8²"},
            ],
        }
    ],
    "arrows": [{"from": "a", "to": "b", "label": "z"}],
}


def test_a_ulp_does_not_move_text_by_a_tenth():
    # Python 3.12's float sum() and 3.11's differ by about one ulp. At a
    # .1f boundary that becomes a 0.1px shift and a different PNG.
    fonts = font_book()

    def placed(x: float) -> str:
        draw = Draw(1, fonts, VIRGIL_FAMILY)
        draw.text(x, 10, "1024", size=20, anchor="start")
        return draw.svg()

    assert placed(380.45) == placed(380.45000000000005)


def test_svg_is_well_formed_and_embeds_both_faces():
    svg = render(TINY)
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    assert "viewBox" in root.attrib
    assert f"font-family: '{VIRGIL_FAMILY}'" in svg
    assert f"font-family: '{MALI_FAMILY}'" in svg
    assert "base64," in svg
    # Virgil has no arrow; that glyph is a Mali run.
    assert 'font-family="\'Mali\'"' in svg
    assert "μ" in svg


def test_render_is_deterministic_and_the_seed_changes_the_strokes():
    assert render(TINY) == render(TINY)
    other = dict(TINY)
    other["style"] = dict(TINY["style"], seed=9)
    assert render(other) != render(TINY)


def test_png_is_a_png_and_stable():
    first = render_png(TINY, scale=1)
    second = render_png(TINY, scale=1)
    assert first.startswith(b"\x89PNG\r\n\x1a\n")
    assert first == second
    assert len(first) > 1000


def test_primitives_are_seeded_and_named():
    book = font_book()
    draw = Draw(5, book, VIRGIL_FAMILY)
    again = Draw(5, book, VIRGIL_FAMILY)
    for pen in (draw, again):
        pen.rect(10, 10, 80, 50, "#bfe8df", "#2c9c8c", hatch=True)
        pen.path("M10,40 L90,40", color="#2c9c8c")
        pen._rough_circle(40, 40, 12, "#777")
    assert draw.svg() == again.svg()
    assert hasattr(Draw, "_smooth")
    assert hasattr(Draw, "_jit")
    assert hasattr(Draw, "_rrect_pts")
    assert hasattr(Draw, "_hachure")
    assert hasattr(Draw, "circle_label")


def test_bundled_font_licences_are_the_ofl_releases():
    virgil = (FONT_DIR / "virgil" / "LICENSE.md").read_text(encoding="utf-8")
    mali = (FONT_DIR / "mali" / "OFL.txt").read_text(encoding="utf-8")
    woff = FONT_DIR / "virgil" / "Virgil.woff2"
    assert woff.stat().st_size > 1000
    assert "SIL Open Font License" in virgil
    assert "Reserved Font Name Virgil" in virgil
    assert "Ellinor Rapp" in virgil
    assert "freeware" not in virgil.lower()
    assert "personal use" not in virgil.lower()
    assert "Copyright 2018 The Mali Project Authors" in mali
    assert "SIL Open Font License" in mali
    assert "freeware" not in mali.lower()
    book = font_book()
    assert VIRGIL_FAMILY in book.faces
    assert book.faces[VIRGIL_FAMILY]["format"] == "woff2"
    assert book.font_for("→", VIRGIL_FAMILY) == MALI_FAMILY
    assert book.font_for("μ", VIRGIL_FAMILY) == VIRGIL_FAMILY


def test_an_empty_circle_draws_a_plus_and_a_dashed_circle_is_dashed():
    empty = render({"groups": [{"id": "g", "blocks": [{"id": "c", "kind": "circle"}]}]})
    assert "> +<" in empty or ">+<" in empty
    dashed = render(
        {"groups": [{"id": "g", "blocks": [{"id": "c", "kind": "circle", "label": "+", "dashed": True}]}]}
    )
    assert 'stroke-dasharray="' in dashed


def test_an_unnamed_note_does_not_steal_a_block_id():
    spec = {
        "groups": [{"id": "_note0", "label": "Group", "blocks": [{"id": "b", "label": "B"}]}],
        "notes": [{"label": "NOTE"}],
        "arrows": [{"from": "b", "to": "_note0", "label": "EDGE"}],
    }
    scene = layout_diagram(load_spec(spec), font_book())
    ids = [box.id for box in scene.frames + scene.blocks + scene.notes]
    assert ids.count("_note0") == 1
    assert scene.notes[0].id != "_note0"


def test_png_font_setup_does_not_follow_a_shared_temp_symlink(tmp_path: Path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep", encoding="utf-8")
    shared = Path(tempfile.gettempdir()) / "sketchgram-fc"
    shared.mkdir(exist_ok=True)
    conf = shared / "fonts.conf"
    if conf.is_symlink() or conf.exists():
        conf.unlink()
    conf.symlink_to(victim)
    import sketchgram.fonts as fonts

    fonts._fc_ready = False
    before = os.environ.get("FONTCONFIG_FILE")
    png = render_png({"title": "font", "groups": [{"id": "g", "blocks": [{"id": "a", "label": "A"}]}]})
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert victim.read_text(encoding="utf-8") == "keep"
    assert os.environ.get("FONTCONFIG_FILE") == before
    conf.unlink()


def test_png_without_the_extra_says_how_to_install_it(monkeypatch):
    import sys

    import pytest

    from sketchgram.render import PngUnavailableError

    monkeypatch.setitem(sys.modules, "cairosvg", None)
    with pytest.raises(PngUnavailableError, match=r"sketchgram\[png\]"):
        render_png(TINY)
    # SVG never needed Cairo in the first place.
    assert render(TINY).startswith("<svg")
