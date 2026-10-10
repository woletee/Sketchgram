"""Every committed spec renders, and the plugin bundle is the shape the docs describe."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from sketchgram import render, render_png
from sketchgram.spec import load_spec

from pngdiff import assert_same_png

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"


def _spec_yamls() -> list[Path]:
    found = []
    for folder in (ROOT / "examples", ROOT / "docs"):
        found.extend(folder.rglob("*.yaml"))
        found.extend(folder.rglob("*.yml"))
    return sorted(found)


def test_every_example_and_docs_yaml_validates_and_renders():
    specs = _spec_yamls()
    assert specs, "expected YAML specs in examples/ and docs/"
    assert any(path.parent.name == "examples" for path in specs)
    assert any(path.parent.name == "docs" for path in specs)
    for spec in specs:
        diagram = load_spec(spec)
        svg = render(diagram)
        ET.fromstring(svg)
        png = render_png(diagram, scale=2)
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        sibling = spec.with_suffix(".png")
        assert sibling.is_file(), f"{spec.name} has no rendered PNG"
        assert_same_png(png, sibling.read_bytes(), spec.name)


def test_skill_quotes_the_worked_examples():
    skill = (PLUGIN / "SKILL.md").read_text(encoding="utf-8")
    front, _, body = skill.partition("---")
    assert front == ""
    meta, _, rest = body.partition("---")
    assert "name: sketchgram" in meta
    assert "description:" in meta
    assert "PyTorch" in meta or "JAX" in meta
    for name in ("from-pytorch.yaml", "from-jax.yaml", "from-prose.yaml"):
        quoted = (ROOT / "docs" / name).read_text(encoding="utf-8").strip()
        assert quoted in rest, name


def test_plugin_manifests_name_the_server():
    claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert claude["name"] == "sketchgram"
    server = claude["mcpServers"]["sketchgram"]
    assert server["command"] == "python3"
    assert server["args"] == ["${CLAUDE_PLUGIN_ROOT}/bin/sketchgram-mcp"]

    project = json.loads((PLUGIN / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
    assert project["mcpServers"]["sketchgram"]["args"] == [
        "${workspaceFolder}/plugin/bin/sketchgram-mcp"
    ]
    rule = (PLUGIN / ".cursor" / "rules" / "sketchgram.mdc").read_text(encoding="utf-8")
    assert rule.startswith("---\n")
    assert "description:" in rule.split("---", 2)[1]

    cursor_plugin = json.loads((PLUGIN / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert cursor_plugin["name"] == "sketchgram"
    assert cursor_plugin["mcpServers"] == "./mcp.json"
    bundled = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    assert bundled["mcpServers"]["sketchgram"]["args"] == [
        "${CURSOR_PLUGIN_ROOT}/bin/sketchgram-mcp"
    ]
    assert (PLUGIN / "bin" / "sketchgram-mcp").is_file()
