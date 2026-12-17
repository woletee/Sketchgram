"""stdio MCP server. A spec goes in, a picture comes out. No model is called.

Install the extra, then run the script:

    pip install 'sketchgram[mcp]'
    sketchgram-mcp

    uvx --from 'sketchgram[mcp]' sketchgram-mcp
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Literal, get_args, get_origin

from sketchgram import __version__
from sketchgram.palettes import PALETTES
from sketchgram.render import render, render_png, write_bytes
from sketchgram.spec import Arrow, Block, Group, Note, SpecError, Style, json_schema, load_spec

# Comments are the annotation. The shape is the one the library was built around.
EXAMPLE_SPEC = """\
# Title across the top. style.seed makes a second run draw the same wobble.
title: Stage 1 VAE backbone
style: {palette: pastel, font: virgil, text_size: large}
groups:
  - id: enc                 # arrows can point at this id
    label: MRI encoder
    color: teal             # teal, orange, purple, pink, gray
    blocks:
      # shrink is the bar height next to the tallest bar. 0.8 is a little shorter.
      - {id: e1, label: E1, sub: "96·128²", shrink: 0.8}
  - id: dec
    label: CT decoder
    color: purple
    blocks:
      - {id: d1, label: D1, sub: "48·256²"}
arrows:
  - {from: e1, to: dec, label: z}   # from / to: a block id or a group id
notes:
  # kind is loss, note, legend, or callout. loss draws the pink card.
  - {kind: loss, label: "β·KL", text: "keeps the latent smooth"}
"""

_BLOCK_KINDS = {
    "bar": "hatched bar; shrink sets the height",
    "card": "label above the box, lines inside",
    "panel": "washed box with all the text inside",
    "input": "gray input chip",
    "latent": "white box with a heavy stroke",
    "output": "white output chip",
    "circle": "small circle, for a plus or a gate",
}
_NOTE_KINDS = {
    "loss": "pink card for a loss term",
    "note": "plain card",
    "legend": "dashed panel with items and a color key",
    "callout": "text with no box",
}
_ARROW_ROUTES = {
    "auto": "straight when the ports line up, otherwise an elbow around the boxes",
    "straight": "a straight line, elbowed only if a box is in the way",
    "orthogonal": "an elbow through the gaps",
    "curve": "a curve, bowed aside if it would cut a box",
}


def main() -> None:
    """Entry point for the sketchgram-mcp console script."""
    try:
        server = build_server()
    except ImportError:
        sys.stderr.write(
            "sketchgram-mcp needs the mcp extra.\n"
            "  pip install 'sketchgram[mcp]'\n"
            "  uvx --from 'sketchgram[mcp]' sketchgram-mcp\n"
        )
        raise SystemExit(1) from None
    server.run(transport="stdio")


def build_server():
    """The stdio server with the four diagram tools. Importing mcp happens here."""
    from mcp.server.mcpserver import Image, MCPServer
    from mcp.server.mcpserver.exceptions import ToolError

    server = MCPServer(
        "sketchgram",
        title="sketchgram",
        version=__version__,
        instructions=(
            "Draw a hand-drawn architecture diagram from a YAML spec. "
            "render_diagram returns PNG as an image and SVG as text. "
            "validate_spec checks a spec, list_styles lists the legal options, "
            "get_spec_schema returns the JSON Schema and an annotated example. "
            "Drawing is local: do not invent pixels and do not call another model."
        ),
    )

    @server.tool(structured_output=False)
    def render_diagram(
        spec: str | dict[str, Any],
        format: Literal["png", "svg"] = "png",
        output_path: str | None = None,
        scale: float = 2.0,
        seed: int | None = None,
    ):
        """Draw a spec. spec is a YAML string or an object.

        format is png (returned as an image) or svg (returned as text). scale is the
        PNG scale, 2 unless you set it; SVG ignores it. seed overrides style.seed for
        this draw. output_path, when set, is also where the file is written.
        """
        diagram = _load(spec, ToolError)
        if seed is not None:
            diagram.style.seed = seed
        try:
            if format == "svg":
                svg = render(diagram)
                if output_path:
                    _write_output(_output_path(output_path, ".svg", ToolError), svg.encode("utf-8"), ToolError)
                return svg
            if not (0 < scale <= 16):
                raise ToolError("scale must be greater than 0 and at most 16")
            png = render_png(diagram, scale=scale)
        except ToolError:
            raise
        except (OSError, RuntimeError, ValueError) as exc:
            raise ToolError(str(exc)) from exc
        if output_path:
            _write_output(_output_path(output_path, ".png", ToolError), png, ToolError)
        return Image(data=png, format="png")

    @server.tool(structured_output=False)
    def validate_spec(spec: str | dict[str, Any]) -> dict[str, Any]:
        """Check a spec. Returns {"ok": true} or {"ok": false, "errors": [...]} with the field named."""
        try:
            diagram = load_spec(spec, allow_paths=False)
            render(diagram)
        except SpecError as exc:
            from sketchgram.cli import explain

            return {"ok": False, "errors": [line for line in explain(exc).splitlines() if line.strip()]}
        except ValueError as exc:
            return {"ok": False, "errors": [str(exc)]}
        return {"ok": True}

    @server.tool(structured_output=False)
    def list_styles() -> dict[str, Any]:
        """Palettes, fonts, text sizes, and the block, arrow, and note options."""
        return {
            "palettes": PALETTES,
            "fonts": _choices(Style, "font"),
            "text_sizes": _choices(Style, "text_size"),
            "blocks": {
                "kinds": _BLOCK_KINDS,
                "shrink": "height relative to the tallest bar, greater than 0 and at most 4",
            },
            "arrows": {
                "routes": _ARROW_ROUTES,
                "fields": _arrow_fields(),
            },
            "notes": {
                "kinds": _NOTE_KINDS,
                "shapes": _choices(Note, "shape"),
                "places": _choices(Note, "place"),
            },
            "groups": {
                "colors": _choices(Group, "color"),
                "flows": _choices(Group, "flow"),
            },
        }

    @server.tool(structured_output=False)
    def get_spec_schema() -> dict[str, Any]:
        """The JSON Schema for a diagram, plus a short annotated YAML example."""
        return {"schema": json_schema(), "example": EXAMPLE_SPEC}

    return server


def _load(spec: str | dict[str, Any], error: type[Exception]):
    try:
        return load_spec(spec, allow_paths=False)
    except SpecError as exc:
        from sketchgram.cli import explain

        raise error(explain(exc)) from exc


def _output_path(raw: str, suffix: str, error: type[Exception]) -> Path:
    path = Path(raw).expanduser()
    if path.suffix.lower() != suffix:
        raise error(f"output must end in {suffix} (got {path.name})")
    if not path.parent.is_dir():
        raise error(f"output directory does not exist: {path.parent}")
    return path


def _write_output(path: Path, data: bytes, error: type[Exception]) -> None:
    try:
        write_bytes(path, data)
    except OSError as exc:
        raise error(str(exc)) from exc


def _arrow_fields() -> list[str]:
    return [field.alias or name for name, field in Arrow.model_fields.items()]


def _assert_options_match() -> None:
    if set(_BLOCK_KINDS) != set(_choices(Block, "kind")):
        raise RuntimeError("block kind notes drifted from the spec")
    if set(_NOTE_KINDS) != set(_choices(Note, "kind")):
        raise RuntimeError("note kind notes drifted from the spec")
    if set(_ARROW_ROUTES) != set(_choices(Arrow, "route")):
        raise RuntimeError("arrow routes drifted from the spec")


def _choices(model: type, field: str) -> list[str]:
    annotation = model.model_fields[field].annotation
    if get_origin(annotation) is Literal:
        return list(get_args(annotation))
    for arg in get_args(annotation):
        if get_origin(arg) is Literal:
            return list(get_args(arg))
    raise TypeError(f"{model.__name__}.{field} is not a literal")


_assert_options_match()


if __name__ == "__main__":
    main()
