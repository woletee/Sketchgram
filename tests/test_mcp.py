"""The stdio MCP server, driven in-process, plus one real stdio boot."""

import asyncio
import base64
import importlib.metadata
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

from sketchgram.mcp_server import build_server
from sketchgram.render import render

TINY = {
    "title": "hello",
    "style": {"palette": "pastel", "font": "virgil", "text_size": "small", "seed": 3},
    "groups": [
        {
            "id": "g",
            "label": "encoder",
            "color": "teal",
            "blocks": [
                {"id": "a", "label": "A", "sub": "8"},
                {"id": "b", "label": "B", "sub": "4", "shrink": 0.6},
            ],
        }
    ],
    "arrows": [{"from": "a", "to": "b", "label": "z"}],
}

TINY_YAML = """\
title: hello
style: {palette: pastel, font: virgil, text_size: small, seed: 3}
groups:
  - id: g
    label: encoder
    color: teal
    blocks:
      - {id: a, label: A, sub: "8"}
      - {id: b, label: B, sub: "4", shrink: 0.6}
arrows:
  - {from: a, to: b, label: z}
"""


def _call(name: str, arguments: dict | None = None):
    async def go():
        async with Client(build_server()) as client:
            return await client.call_tool(name, arguments or {})

    return asyncio.run(asyncio.wait_for(go(), timeout=30))


def _text(result) -> str:
    return "\n".join(block.text for block in result.content if getattr(block, "type", None) == "text")


def _json(result) -> dict:
    return json.loads(_text(result))


def test_console_script_is_installed():
    names = {entry.name for entry in importlib.metadata.entry_points(group="console_scripts")}
    assert "sketchgram-mcp" in names
    assert "sketchgram" in names


def test_four_tools_are_listed():
    async def go():
        async with Client(build_server()) as client:
            listed = await client.list_tools()
            return {tool.name: tool.description or "" for tool in listed.tools}

    tools = asyncio.run(asyncio.wait_for(go(), timeout=30))
    assert set(tools) == {"render_diagram", "validate_spec", "list_styles", "get_spec_schema"}
    assert "png" in tools["render_diagram"]
    assert "svg" in tools["render_diagram"]


def test_validate_spec_accepts_yaml_and_names_bad_fields():
    ok = _json(_call("validate_spec", {"spec": TINY_YAML}))
    assert ok == {"ok": True}
    also = _json(_call("validate_spec", {"spec": TINY}))
    assert also["ok"] is True

    bad = _json(
        _call(
            "validate_spec",
            {
                "spec": {
                    "groups": [
                        {
                            "id": "g",
                            "color": "navy",
                            "blocks": [{"id": "a", "label": "A", "shrink": 0}],
                        }
                    ]
                }
            },
        )
    )
    assert bad["ok"] is False
    joined = "\n".join(bad["errors"])
    assert "groups.0.color" in joined
    assert "groups.0.blocks.0.shrink" in joined

    dangling = _json(
        _call(
            "validate_spec",
            {
                "spec": "groups:\n  - {id: a, blocks: [{id: b, label: B}]}\narrows:\n  - {from: b, to: missing}\n"
            },
        )
    )
    assert dangling["ok"] is False
    assert any("arrows.0.to" in line for line in dangling["errors"])


def test_list_styles_covers_palette_font_and_kinds():
    styles = _json(_call("list_styles"))
    assert set(styles["palettes"]) == {"pastel"}
    assert set(styles["palettes"]["pastel"]) == {"teal", "orange", "purple", "pink", "gray"}
    assert styles["palettes"]["pastel"]["teal"]["fill"].startswith("#")
    assert styles["fonts"] == ["virgil", "mali"]
    assert styles["text_sizes"] == ["small", "medium", "large"]
    assert set(styles["blocks"]["kinds"]) >= {"bar", "card", "latent", "circle"}
    assert set(styles["arrows"]["routes"]) >= {"auto", "straight", "orthogonal", "curve"}
    assert set(styles["notes"]["kinds"]) >= {"loss", "note", "legend", "callout"}
    assert "above" in styles["notes"]["places"]


def test_get_spec_schema_includes_an_annotated_example():
    payload = _json(_call("get_spec_schema"))
    schema = payload["schema"]
    assert schema["properties"].keys() >= {"title", "style", "groups", "arrows", "notes"}
    example = payload["example"]
    assert "title: Stage 1 VAE backbone" in example
    assert "shrink: 0.8" in example
    assert "from: e1" in example
    assert "#" in example  # the comments are the annotation


def test_render_diagram_svg_text_and_png_image(tmp_path: Path):
    svg = _call("render_diagram", {"spec": TINY_YAML, "format": "svg", "seed": 3})
    assert svg.is_error is False
    assert _text(svg) == render(TINY)
    again = _call("render_diagram", {"spec": TINY, "format": "svg"})
    assert _text(again) == _text(svg)
    other = _call("render_diagram", {"spec": TINY, "format": "svg", "seed": 9})
    assert _text(other) != _text(svg)

    png_path = tmp_path / "out.png"
    png = _call(
        "render_diagram",
        {"spec": TINY, "format": "png", "scale": 1, "output_path": str(png_path)},
    )
    images = [block for block in png.content if getattr(block, "type", None) == "image"]
    assert len(images) == 1
    assert images[0].mime_type == "image/png"
    raw = base64.b64decode(images[0].data)
    assert raw.startswith(b"\x89PNG\r\n\x1a\n")
    assert png_path.read_bytes() == raw

    svg_path = tmp_path / "out.svg"
    saved = _call("render_diagram", {"spec": TINY_YAML, "format": "svg", "output_path": str(svg_path)})
    assert svg_path.read_text(encoding="utf-8") == _text(saved)


def test_render_diagram_names_the_bad_field():
    result = _call(
        "render_diagram",
        {"spec": "groups:\n  - {id: g, color: navy, blocks: []}\n", "format": "svg"},
    )
    assert result.is_error is True
    assert "groups.0.color" in _text(result)


def test_mcp_does_not_read_a_spec_path_or_write_the_wrong_suffix(tmp_path: Path):
    secret = tmp_path / "secret.yaml"
    secret.write_text("title: SECRET_TITLE\n", encoding="utf-8")
    read = _call("render_diagram", {"spec": str(secret), "format": "svg"})
    assert read.is_error is True
    assert "SECRET_TITLE" not in _text(read)

    script = tmp_path / "out.sh"
    wrote = _call(
        "render_diagram",
        {"spec": TINY, "format": "svg", "output_path": str(script)},
    )
    assert wrote.is_error is True
    assert not script.exists()


def test_validate_spec_rejects_a_picture_it_cannot_draw():
    missing = _json(_call("validate_spec", {"spec": "title: 你好\n"}))
    assert missing["ok"] is False
    assert any("你" in line for line in missing["errors"])

    cycle = _json(
        _call(
            "validate_spec",
            {
                "spec": (
                    "groups:\n  - {id: g, blocks: [{id: b, label: B}]}\n"
                    "notes:\n  - {id: n1, attach: n2, label: A}\n"
                    "  - {id: n2, attach: n1, label: B}\n"
                )
            },
        )
    )
    assert cycle["ok"] is False

    drawn = _call("render_diagram", {"spec": "title: 你好\n", "format": "svg"})
    assert drawn.is_error is True
    assert "你" in _text(drawn)


def test_list_styles_names_arrow_stroke_width():
    styles = _json(_call("list_styles"))
    assert "sw" in styles["arrows"]["fields"]


def test_stdio_script_lists_the_tools():
    async def go():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "sketchgram.mcp_server"],
        )
        async with Client(params) as client:
            listed = await client.list_tools()
            names = {tool.name for tool in listed.tools}
            checked = await client.call_tool("validate_spec", {"spec": TINY})
            return names, checked

    names, checked = asyncio.run(asyncio.wait_for(go(), timeout=30))
    assert names == {"render_diagram", "validate_spec", "list_styles", "get_spec_schema"}
    assert json.loads(_text(checked)) == {"ok": True}
