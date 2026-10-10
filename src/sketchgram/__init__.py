"""Hand-drawn architecture diagrams from a YAML spec.

Rendering never calls a model. A spec, a seed and the two bundled fonts
decide the picture.
"""

from sketchgram.fonts import MALI_FAMILY, VIRGIL_FAMILY
from sketchgram.palettes import COLORS, PALETTES
from sketchgram.render import render, render_png
from sketchgram.spec import Diagram, SpecError, json_schema, load_spec, schema_path

__version__ = "0.1.0"

__all__ = [
    "COLORS",
    "Diagram",
    "MALI_FAMILY",
    "PALETTES",
    "SpecError",
    "VIRGIL_FAMILY",
    "__version__",
    "json_schema",
    "load_spec",
    "render",
    "render_png",
    "schema_path",
]
