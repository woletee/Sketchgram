"""Turn a spec into an SVG string, and optionally a PNG."""

from __future__ import annotations

import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from sketchgram.draw import Draw, coord
from sketchgram.fonts import activate_fontconfig, font_book
from sketchgram.layout import Box, Label, Scene, layout_diagram
from sketchgram.spec import Diagram, load_spec

PNG_EXTRA_HINT = (
    "PNG output needs the png extra (CairoSVG, plus the Cairo system library):\n"
    "  pip install 'sketchgram[png]'\n"
    "SVG output works without it."
)


class PngUnavailableError(RuntimeError):
    """PNG was asked for, but CairoSVG or the Cairo library is not installed."""


def render(spec: Diagram | dict | str | Path) -> str:
    """Draw `spec` (a dict, a YAML/JSON string, or a path) and return an SVG document."""
    diagram = load_spec(spec)
    fonts = font_book()
    scene = layout_diagram(diagram, fonts)
    return _draw(scene, fonts)


def render_png(
    spec: Diagram | dict | str | Path,
    dest: str | Path | None = None,
    *,
    scale: float = 2.0,
) -> bytes:
    """Rasterise `spec` with CairoSVG. Writes `dest` when it is given and returns the PNG bytes."""
    diagram = load_spec(spec)
    fonts = font_book()
    svg = _draw(layout_diagram(diagram, fonts), fonts, text_as_paths=True)
    # Fonts first: FONTCONFIG_FILE is only honoured if fontconfig has
    # not initialised yet, which loading Cairo may already trigger.
    conf = activate_fontconfig()
    previous = os.environ.get("FONTCONFIG_FILE")
    os.environ["FONTCONFIG_FILE"] = str(conf)
    try:
        try:
            with _cairo_dll_visible():
                import cairosvg
        except (ImportError, OSError) as exc:
            raise PngUnavailableError(
                f"{PNG_EXTRA_HINT}\n(underlying error: {exc})"
            ) from None
        png = cairosvg.svg2png(
            bytestring=svg.encode("utf-8"),
            scale=scale,
            background_color="white",
        )
    except OSError as exc:
        if "cairo" in str(exc).lower():
            raise PngUnavailableError(PNG_EXTRA_HINT) from None
        raise
    finally:
        if previous is None:
            os.environ.pop("FONTCONFIG_FILE", None)
        else:
            os.environ["FONTCONFIG_FILE"] = previous
    if dest is not None:
        Path(dest).write_bytes(png)
    return png


@contextmanager
def _cairo_dll_visible():
    """On Windows, help cairocffi find an MSYS2-installed Cairo.

    cairocffi locates Cairo by bare DLL name through
    ctypes.util.find_library, which does not search MSYS2's bin
    directory (the usual Windows Cairo install), and Python's DLL
    search no longer follows PATH. So: register the directory, preload
    the DLL by full path, and answer find_library('cairo...') with that
    path for the duration of the import. Directories come from
    CAIROCFFI_DLL_DIRECTORIES when set, else common MSYS2 locations.
    """
    if sys.platform != "win32":
        yield
        return
    configured = os.environ.get("CAIROCFFI_DLL_DIRECTORIES")
    if configured:
        directories = configured.split(os.pathsep)
    else:
        candidates = [
            Path(r"C:\msys64\ucrt64\bin"),
            Path(r"C:\msys64\mingw64\bin"),
            Path(r"C:\msys64\clang64\bin"),
        ]
        directories = [
            str(p) for p in candidates if (p / "libcairo-2.dll").exists()
        ]
        if directories:
            os.environ["CAIROCFFI_DLL_DIRECTORIES"] = os.pathsep.join(directories)
    dll = None
    for directory in directories:
        if directory and Path(directory).is_dir():
            try:
                os.add_dll_directory(directory)
            except (AttributeError, OSError):
                pass
            candidate = Path(directory) / "libcairo-2.dll"
            if dll is None and candidate.exists():
                dll = candidate
                try:
                    import ctypes

                    ctypes.CDLL(str(dll))
                except OSError:
                    pass
    if dll is None:
        yield
        return
    import ctypes.util

    original = ctypes.util.find_library

    def find_library(name):
        if name and "cairo" in name:
            return str(dll)
        return original(name)

    ctypes.util.find_library = find_library
    try:
        yield
    finally:
        ctypes.util.find_library = original


def write_bytes(path: Path, data: bytes) -> None:
    """Replace `path` without using a fixed sibling name.

    `out.svg.tmp` is truncated before the render finishes, and a write
    through that name follows a symlink.
    """
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _draw(scene: Scene, fonts, text_as_paths: bool = False) -> str:
    draw = Draw(scene.seed, fonts, scene.primary, text_as_paths=text_as_paths)
    draw.add(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{scene.width}" height="{scene.height}" '
        f'viewBox="0 0 {scene.width} {scene.height}">'
    )
    draw.add("<defs><style>")
    draw.add(fonts.face_css())
    draw.add("</style></defs>")
    draw.rect(0, 0, scene.width, scene.height, scene.background, scene.background, rx=0, sw=0)
    if scene.star:
        cx, cy, r = scene.star
        draw.star(cx, cy, r, "#d9a400")
    if scene.badge:
        _shape(draw, scene.badge)
    for box in scene.frames:
        _shape(draw, box)
    for box in scene.blocks:
        _shape(draw, box)
    for box in scene.notes:
        _shape(draw, box)
    for arrow in scene.arrows:
        draw.path(arrow.d, color=arrow.color, sw=arrow.sw, dash=arrow.dash, marker=arrow.marker)
    for label in scene.labels:
        _label(draw, label, fonts, scene.primary)
    for box in [scene.badge] if scene.badge else []:
        for label in box.labels:
            _label(draw, label, fonts, scene.primary)
    for box in scene.frames + scene.blocks + scene.notes:
        for label in box.labels:
            _label(draw, label, fonts, scene.primary)
    for arrow in scene.arrows:
        if arrow.label:
            _label(draw, arrow.label, fonts, scene.primary)
    draw.add("</svg>")
    return draw.svg()


def _shape(draw: Draw, box: Box) -> None:
    if box.kind == "text" or (box.kind == "group" and not box.frame):
        return
    opened = False
    if box.rotate and box.pivot:
        px, py = box.pivot
        draw.add(f'<g transform="rotate({coord(box.rotate, 2)} {coord(px)} {coord(py)})">')
        opened = True
    if box.kind == "circle":
        r = min(box.w, box.h) / 2
        draw.add(f'<circle cx="{coord(box.cx)}" cy="{coord(box.cy)}" r="{coord(r)}" fill="{box.fill}"/>')
        draw._rough_circle(box.cx, box.cy, r, box.stroke, sw=box.sw, dash=box.dash)
    else:
        draw.rect(
            box.x, box.y, box.w, box.h, box.fill, box.stroke,
            rx=box.rx, sw=box.sw, dash=box.dash, hatch=box.hatch,
        )
        for chip in box.chips:
            draw.rect(
                chip.x, chip.y, chip.w, chip.h, chip.fill, chip.stroke,
                rx=5, sw=1.4, dash=chip.dash,
            )
    if opened:
        draw.add("</g>")


def _label(draw: Draw, label: Label, fonts, primary: str) -> None:
    opened = False
    if label.rotate and label.pivot:
        px, py = label.pivot
        draw.add(f'<g transform="rotate({coord(label.rotate, 2)} {coord(px)} {coord(py)})">')
        opened = True
    if label.halo and label.text:
        width = fonts.measure(label.text, primary, label.size)
        if label.anchor == "middle":
            hx = label.x - width / 2 - 7
        elif label.anchor == "end":
            hx = label.x - width - 7
        else:
            hx = label.x - 7
        draw.rect(
            hx, label.y - label.size * 0.82, width + 14, label.size + 8,
            "#ffffff", "#ffffff", rx=4, sw=0,
        )
    draw.text(
        label.x, label.y, label.text, size=label.size, anchor=label.anchor,
        weight=label.weight, fill=label.fill,
    )
    if opened:
        draw.add("</g>")
