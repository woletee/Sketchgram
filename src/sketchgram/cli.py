"""Draw a spec from the shell: sketchgram diagram.yaml -o out.png."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from pydantic import ValidationError

from sketchgram import __version__
from sketchgram.render import render, render_png
from sketchgram.spec import SpecError, json_schema, load_spec


def main(argv: list[str] | None = None) -> None:
    sys.exit(run(argv))


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sketchgram",
        description="Draw a hand-drawn diagram from a YAML spec.",
    )
    parser.add_argument("spec", nargs="?", help="path to a YAML or JSON spec")
    parser.add_argument("-o", "--output", help="where to write the picture (.svg or .png)")
    parser.add_argument("--watch", action="store_true", help="redraw when the spec file changes")
    parser.add_argument("--seed", type=int, default=None, help="override style.seed for this run")
    parser.add_argument(
        "--scale",
        type=float,
        default=2.0,
        help="PNG raster scale (default 2). Ignored for SVG.",
    )
    parser.add_argument("--schema", action="store_true", help="print the JSON Schema and exit")
    parser.add_argument("--version", action="version", version=f"sketchgram {__version__}")
    args = parser.parse_args(argv)

    if args.schema:
        print(json.dumps(json_schema(), indent=2))
        return 0
    if not args.spec:
        return _fail("give a spec file, or pass --schema to print the JSON Schema")
    if not args.output:
        return _fail("give an output path with -o (a .svg or a .png)")
    if not (0 < args.scale <= 16):
        return _fail("--scale must be greater than 0 and at most 16")

    spec_path = Path(args.spec)
    if not spec_path.is_file():
        return _fail(f"spec file not found: {args.spec}")
    output = Path(args.output)
    if output.suffix.lower() not in {".svg", ".png"}:
        return _fail(f"output must end in .svg or .png (got {output.name})")
    if not output.parent.is_dir():
        return _fail(f"output directory does not exist: {output.parent}")

    if args.watch:
        return watch(spec_path, output, args.seed, args.scale)
    try:
        render_file(spec_path, output, seed=args.seed, scale=args.scale)
    except SpecError as exc:
        return _fail(explain(exc))
    except (OSError, ValueError) as exc:
        return _fail(str(exc))
    return 0


def render_file(spec_path: Path, output: Path, *, seed: int | None, scale: float) -> None:
    """Load `spec_path`, optionally override the seed, and write `output`."""
    diagram = load_spec(spec_path)
    if seed is not None:
        diagram.style.seed = seed
    tmp = output.with_name(output.name + ".tmp")
    try:
        if output.suffix.lower() == ".svg":
            tmp.write_text(render(diagram), encoding="utf-8")
        else:
            render_png(diagram, tmp, scale=scale)
        tmp.replace(output)
    finally:
        if tmp.exists():
            tmp.unlink()


def watch(
    spec_path: Path,
    output: Path,
    seed: int | None = None,
    scale: float = 2.0,
    *,
    interval: float = 0.2,
    stop=None,
) -> int:
    """Redraw whenever the spec's bytes change. `stop()` ends the loop when true."""
    print(f"watching {spec_path} -> {output}", file=sys.stderr)
    seen: bytes | None = None
    try:
        while True:
            if stop is not None and stop():
                return 0
            try:
                token = spec_path.read_bytes()
            except OSError as exc:
                print(f"sketchgram: {exc}", file=sys.stderr)
                time.sleep(interval)
                continue
            if token != seen:
                try:
                    render_file(spec_path, output, seed=seed, scale=scale)
                except SpecError as exc:
                    _fail(explain(exc))
                except (OSError, ValueError) as exc:
                    _fail(str(exc))
                else:
                    print(f"wrote {output}", file=sys.stderr)
                seen = token
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0


def explain(exc: SpecError) -> str:
    """One line per problem, each pointing at the spec field that failed."""
    cause = exc.__cause__
    if isinstance(cause, ValidationError):
        lines = []
        for err in cause.errors():
            loc = ".".join(str(part) for part in err["loc"])
            msg = err["msg"]
            prefix = "Value error, "
            if msg.startswith(prefix):
                msg = msg[len(prefix) :]
            lines.append(f"{loc}: {msg}" if loc else msg)
        if lines:
            return "\n".join(lines)
    return str(exc)


def _fail(message: str) -> int:
    text = (message or "could not draw that spec").strip()
    print("sketchgram: " + text.replace("\n", "\nsketchgram: "), file=sys.stderr)
    return 2
