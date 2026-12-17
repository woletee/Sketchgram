"""Virgil (primary hand font) and Mali (per-glyph fallback), both SIL OFL 1.1.

Virgil is the official Excalidraw release (family name "Virgil 3 YOFF"), shipped
as the upstream woff2 plus its LICENSE.md. Mali Regular is the upstream ttf
plus OFL.txt. A TrueType copy of Virgil is unpacked only in a temp directory
so Cairo can draw PNGs; that file is not part of the package.
"""

from __future__ import annotations

import hashlib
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
_fc_conf: Path | None = None


def activate_fontconfig() -> Path:
    """Build a private fontconfig file so Cairo's PNG matches the SVG.

    The directory lives under the user's cache and is named from the font
    bytes. A shared /tmp folder would let another user plant a face, or a
    symlink that `write_text` would follow.
    """
    global _fc_ready, _fc_conf
    if _fc_ready and _fc_conf is not None:
        return _fc_conf
    dest = _font_cache_dir()
    cache = dest / "cache"
    cache.mkdir(mode=0o700, exist_ok=True)
    os.chmod(cache, 0o700)

    def save_virgil(tmp: Path) -> None:
        font = TTFont(VIRGIL_PATH)
        font.flavor = None
        font.save(str(tmp))

    _publish(dest / "Virgil.ttf", save_virgil)
    _publish(dest / "Mali-Regular.ttf", lambda tmp: shutil.copyfile(MALI_PATH, tmp))
    _register_windows_fonts(dest / "Virgil.ttf", dest / "Mali-Regular.ttf")
    conf = dest / "fonts.conf"
    text = (
        '<?xml version="1.0"?>\n'
        "<fontconfig>\n"
        f"  <dir>{dest.as_posix()}</dir>\n"
        f"  <cachedir>{cache.as_posix()}</cachedir>\n"
        "</fontconfig>\n"
    )
    _publish(conf, lambda tmp: tmp.write_text(text, encoding="utf-8"))
    if shutil.which("fc-cache"):
        subprocess.run(["fc-cache", "-f", str(dest)], check=False, capture_output=True)
    _fc_conf = conf
    _fc_ready = True
    return conf


def _font_cache_dir() -> Path:
    digest = hashlib.sha256()
    digest.update(VIRGIL_PATH.read_bytes())
    digest.update(MALI_PATH.read_bytes())
    root = Path.home() / ".cache" / "sketchgram"
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    dest = root / digest.hexdigest()[:16]
    if dest.is_symlink():
        raise OSError(f"font cache {dest} is a symlink")
    dest.mkdir(mode=0o700, exist_ok=True)
    os.chmod(dest, 0o700)
    if hasattr(os, "getuid") and dest.stat().st_uid != os.getuid():
        raise OSError(f"font cache {dest} is not owned by this user")
    return dest


def _publish(path: Path, write) -> None:
    if path.is_symlink():
        path.unlink()
    if path.exists() and path.stat().st_size > 0:
        return
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    os.close(fd)
    tmp = Path(name)
    try:
        write(tmp)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _register_windows_fonts(*paths: Path) -> None:
    """Make the bundled faces visible to Cairo's Win32 font backend.

    fontconfig (FONTCONFIG_FILE) covers Linux/macOS; on Windows Cairo
    may consult GDI instead, which only sees registered fonts.
    FR_PRIVATE keeps the registration scoped to this process.
    """
    import sys

    if sys.platform != "win32":
        return
    try:
        import ctypes

        gdi32 = ctypes.windll.gdi32
        for path in paths:
            gdi32.AddFontResourceExW(str(path), 0x10, None)
    except (AttributeError, OSError):
        pass
