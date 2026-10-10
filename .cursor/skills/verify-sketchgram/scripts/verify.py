#!/usr/bin/env python3
"""Render every committed spec and drive the MCP server over stdio.

Evidence is written to artifacts/verify-sketchgram/report.txt and is not
deleted when this process exits.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
REPORT = ROOT / "artifacts" / "verify-sketchgram" / "report.txt"
PLUGIN = ROOT / "plugin"


def doctor() -> list[str]:
    """Return problems. An empty list means this checkout can be driven."""
    problems = []
    try:
        import sketchgram  # noqa: F401
    except ImportError as exc:
        problems.append(f"import sketchgram failed: {exc}")
    try:
        import cairosvg  # noqa: F401
    except ImportError as exc:
        problems.append(f"import cairosvg failed: {exc}")
    try:
        import mcp  # noqa: F401
    except ImportError as exc:
        problems.append(f"import mcp failed: {exc}")
    if shutil.which("fc-cache") is None:
        problems.append("fc-cache is not on PATH")
    return problems


def _specs() -> list[Path]:
    found = []
    for folder in (ROOT / "examples", ROOT / "docs"):
        found.extend(sorted(folder.glob("*.yaml")))
    return found


def render_specs() -> list[str]:
    from sketchgram import render, render_png

    lines = []
    for spec in _specs():
        svg = render(spec)
        png = render_png(spec, scale=1)
        if not svg.startswith("<svg ") and "<svg " not in svg:
            raise SystemExit(f"{spec.name}: SVG did not start as an svg document")
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit(f"{spec.name}: PNG magic missing")
        lines.append(f"render {spec.relative_to(ROOT)} svg={len(svg)} png={len(png)}")
    return lines


def drive_mcp() -> list[str]:
    from mcp import Client, StdioServerParameters

    spec = (ROOT / "examples" / "vae.yaml").read_text(encoding="utf-8")

    async def go():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "sketchgram.mcp_server"],
        )
        async with Client(params) as client:
            listed = await client.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            checked = await client.call_tool("validate_spec", {"spec": spec})
            drawn = await client.call_tool(
                "render_diagram",
                {"spec": spec, "format": "svg"},
            )
            return names, checked, drawn

    names, checked, drawn = asyncio.run(asyncio.wait_for(go(), timeout=60))
    expected = ["get_spec_schema", "list_styles", "render_diagram", "validate_spec"]
    if names != expected:
        raise SystemExit(f"MCP tools were {names}, expected {expected}")
    if checked.is_error:
        raise SystemExit(f"validate_spec failed: {_text(checked)}")
    body = json.loads(_text(checked))
    if body.get("ok") is not True:
        raise SystemExit(f"validate_spec was not ok: {body}")
    if drawn.is_error or "<svg" not in _text(drawn):
        raise SystemExit("render_diagram did not return an SVG")
    return [
        f"mcp stdio tools={','.join(names)}",
        "mcp validate examples/vae.yaml ok=true",
        f"mcp render examples/vae.yaml svg={len(_text(drawn))}",
    ]


def _text(result) -> str:
    return "\n".join(
        block.text for block in result.content if getattr(block, "type", None) == "text"
    )


def check_plugin_shape() -> list[str]:
    """Cursor plugin files this repo can check without the marketplace."""
    lines = []
    manifest = json.loads((PLUGIN / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
    for key in ("name", "mcpServers"):
        if key not in manifest:
            raise SystemExit(f"plugin/.cursor-plugin/plugin.json is missing {key}")
    mcp_rel = manifest["mcpServers"]
    mcp_path = (PLUGIN / mcp_rel).resolve()
    if not mcp_path.is_file():
        raise SystemExit(f"Cursor mcpServers path does not exist: {mcp_rel}")
    servers = json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"]
    if "sketchgram" not in servers:
        raise SystemExit("plugin/mcp.json has no sketchgram server")
    if not (PLUGIN / "SKILL.md").is_file():
        raise SystemExit("plugin/SKILL.md is missing")
    rules = PLUGIN / manifest.get("rules", "rules")
    if not rules.is_dir():
        raise SystemExit(f"Cursor rules path does not exist: {rules}")
    claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    if "name" not in claude or "mcpServers" not in claude:
        raise SystemExit("plugin/.claude-plugin/plugin.json is missing name or mcpServers")
    lines.append("cursor plugin shape ok")
    lines.append("claude plugin manifest has name and mcpServers")
    claude_bin = shutil.which("claude")
    if claude_bin is None:
        lines.append("claude plugin validate skipped: claude is not on PATH")
    else:
        lines.append(f"claude on PATH at {claude_bin}")
    return lines


def main() -> int:
    if "--doctor" in sys.argv:
        problems = doctor()
        if problems:
            print("\n".join(problems), file=sys.stderr)
            return 1
        print("doctor ok")
        return 0
    problems = doctor()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    lines = ["doctor ok", *render_specs(), *drive_mcp(), *check_plugin_shape()]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
