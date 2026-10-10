"""Virgil (primary hand font) and Mali (per-glyph fallback), both SIL OFL 1.1.

Virgil is the official Excalidraw release (family name "Virgil 3 YOFF"), shipped
as the upstream woff2 plus its LICENSE.md. Mali Regular is the upstream ttf
plus OFL.txt. A TrueType copy of Virgil is unpacked only in a temp directory
so Cairo can draw PNGs; that file is not part of the package.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont

FONT_DIR = Path(__file__).resolve().parent / "fonts"
VIRGIL_PATH = FONT_DIR / "virgil" / "Virgil.woff2"
MALI_PATH = FONT_DIR / "mali" / "Mali-Regular.ttf"

VIRGIL_FAMILY = "Virgil 3 YOFF"
MALI_FAMILY = "Mali"

# Always applied. No hand font has U+2016; two strokes read the same.
_ALWAYS = {"‖": "||"}
# Used only when neither bundled font has the character.
_IF_MISSING = {"★": "*", "☆": "*"}


def _load_face(path: Path) -> dict:
    font = TTFont(path)
    return {
        "cmap": font.getBestCmap() or {},
        "hmtx": font["hmtx"].metrics,
        "upm": font["head"].unitsPerEm,
        "bytes": path.read_bytes(),
        "format": "woff2" if font.flavor == "woff2" else "truetype",
    }


class FontBook:
    def __init__(self) -> None:
        self.faces = {
            VIRGIL_FAMILY: _load_face(VIRGIL_PATH),
            MALI_FAMILY: _load_face(MALI_PATH),
        }

    def family(self, choice: str) -> str:
        if choice == "virgil":
            return VIRGIL_FAMILY
        if choice == "mali":
            return MALI_FAMILY
        raise ValueError(f"unknown font {choice!r} (expected 'virgil' or 'mali')")

    def normalize(self, text: str, primary: str) -> str:
        for src, dst in _ALWAYS.items():
            text = text.replace(src, dst)
        out: list[str] = []
        for ch in text:
            if ch == " " or self._covered(ch, primary):
                out.append(ch)
                continue
            repl = _IF_MISSING.get(ch)
            if repl is None:
                raise ValueError(f"no hand font has {ch!r} (U+{ord(ch):04X})")
            out.append(repl)
        return "".join(out)

    def _covered(self, ch: str, primary: str) -> bool:
        code = ord(ch)
        if code in self.faces[primary]["cmap"]:
            return True
        return any(code in face["cmap"] for face in self.faces.values())

    def font_for(self, ch: str, primary: str) -> str:
        """Preferred family for one character, then the other bundled face."""
        if ch == " " or ord(ch) in self.faces[primary]["cmap"]:
            return primary
        for name, face in self.faces.items():
            if name != primary and ord(ch) in face["cmap"]:
                return name
        raise ValueError(f"no hand font has {ch!r} (U+{ord(ch):04X})")

    def width(self, text: str, family: str, size: float) -> float:
        face = self.faces[family]
        total = 0.0
        for ch in text:
            glyph = face["cmap"].get(ord(ch))
            total += face["hmtx"][glyph][0] if glyph else face["upm"] * 0.3
        return total * size / face["upm"]

    def measure(self, text: str, primary: str, size: float) -> float:
        text = self.normalize(text, primary)
        return sum(self.width(ch, self.font_for(ch, primary), size) for ch in text)

    def face_css(self) -> str:
        rules = []
        for family, face in self.faces.items():
            import base64

            b64 = base64.b64encode(face["bytes"]).decode("ascii")
            mime = "font/woff2" if face["format"] == "woff2" else "font/ttf"
            fmt = "woff2" if face["format"] == "woff2" else "truetype"
            rules.append(
                "@font-face { font-family: '%s'; src: url(data:%s;base64,%s) format('%s'); }"
                % (family, mime, b64, fmt)
            )
        return "\n".join(rules)


@lru_cache(maxsize=1)
def font_book() -> FontBook:
    return FontBook()


_fc_ready = False


def activate_fontconfig() -> None:
    """Point fontconfig at our faces so Cairo's PNG renderer matches the SVG."""
    global _fc_ready
    if _fc_ready:
        return
    dest = Path(tempfile.gettempdir()) / "sketchgram-fc"
    dest.mkdir(parents=True, exist_ok=True)
    cache = dest / "cache"
    cache.mkdir(exist_ok=True)
    virgil_ttf = dest / "Virgil.ttf"
    if not virgil_ttf.exists() or virgil_ttf.stat().st_size == 0:
        font = TTFont(VIRGIL_PATH)
        font.flavor = None
        font.save(str(virgil_ttf))
    mali_dst = dest / "Mali-Regular.ttf"
    if not mali_dst.exists():
        shutil.copyfile(MALI_PATH, mali_dst)
    conf = dest / "fonts.conf"
    conf.write_text(
        "<?xml version=\"1.0\"?>\n"
        "<fontconfig>\n"
        f"  <dir>{dest}</dir>\n"
        f"  <cachedir>{cache}</cachedir>\n"
        "</fontconfig>\n",
        encoding="utf-8",
    )
    os.environ["FONTCONFIG_FILE"] = str(conf)
    subprocess.run(["fc-cache", "-f", str(dest)], check=False, capture_output=True)
    _fc_ready = True
