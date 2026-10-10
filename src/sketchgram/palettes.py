"""Named colour palettes. `pastel` is the hand-drawn stage-1 set."""

from __future__ import annotations

COLORS = ("teal", "orange", "purple", "pink", "gray")

# fill: block body, stroke: outline, bg: group wash, dark: titles
PALETTES: dict[str, dict[str, dict[str, str]]] = {
    "pastel": {
        "teal": {"fill": "#bfe8df", "stroke": "#2c9c8c", "bg": "#f2fbf9", "dark": "#1b6e64"},
        "orange": {"fill": "#ffd8ad", "stroke": "#e8902f", "bg": "#fff6ec", "dark": "#a65c10"},
        "purple": {"fill": "#dccbf6", "stroke": "#8462c8", "bg": "#faf7fe", "dark": "#4e3790"},
        "pink": {"fill": "#ffd2dc", "stroke": "#df4f78", "bg": "#fff5f7", "dark": "#a31f45"},
        "gray": {"fill": "#ececec", "stroke": "#888888", "bg": "#f7f7f7", "dark": "#333333"},
    }
}

WARN = "#d9342b"
MUTED = "#666666"
INK = "#222222"
PAPER = "#ffffff"

PALETTE_NAMES = tuple(PALETTES)


def palette(name: str) -> dict[str, dict[str, str]]:
    try:
        return PALETTES[name]
    except KeyError as exc:
        known = ", ".join(PALETTE_NAMES)
        raise ValueError(f"unknown palette {name!r} (expected one of: {known})") from exc
