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
        "font": font,
        "glyphs": font.getGlyphSet(),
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

    def outline_path(self, text: str, family: str) -> tuple[str, int]:
        """Glyph outlines for `text` as an SVG path, in font units.

        PNG rendering draws these paths instead of <text>: Cairo's font
        lookup is platform-dependent (fontconfig on Linux, Quartz/GDI
        elsewhere) and silently falls back to a default face when the
        bundled hand fonts are not registered with that stack, so the
        same diagram came out in the wrong font on macOS/Windows.
        Outlines rasterise identically everywhere.
        """
        face = self.faces[family]
        cache = face.setdefault("outlines", {})
        if text in cache:
            return cache[text], face["upm"]
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen

        pen = SVGPathPen(face["glyphs"])
        x = 0.0
        for ch in text:
            glyph = face["cmap"].get(ord(ch))
            if glyph and ch != " ":
                face["glyphs"][glyph].draw(
                    TransformPen(pen, (1, 0, 0, 1, x, 0))
                )
            x += face["hmtx"][glyph][0] if glyph else face["upm"] * 0.3
        d = pen.getCommands()
        cache[text] = d
        return d, face["upm"]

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
    _register_fontconfig_fonts(dest / "Virgil.ttf", dest / "Mali-Regular.ttf")
    _register_macos_fonts(dest / "Virgil.ttf", dest / "Mali-Regular.ttf")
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


_fc_lib = None


def _register_fontconfig_fonts(*paths: Path) -> None:
    """Add the bundled faces to fontconfig's live configuration.

    FONTCONFIG_FILE alone is fragile: it is only honoured if fontconfig
    has not initialised yet, and some Cairo builds initialise it while
    loading. FcConfigAppFontAddFile registers the files with the
    already-loaded fontconfig (the same shared library Cairo links),
    so family lookup finds Virgil/Mali regardless of timing.
    """
    global _fc_lib
    if _fc_lib is not None:
        return
    import ctypes
    import ctypes.util
    import sys

    candidates: list[str] = []
    if sys.platform == "win32":
        dirs = os.environ.get("CAIROCFFI_DLL_DIRECTORIES", "").split(os.pathsep)
        dirs += [r"C:\msys64\ucrt64\bin", r"C:\msys64\mingw64\bin",
                 r"C:\msys64\clang64\bin"]
        candidates += [str(Path(d) / "libfontconfig-1.dll") for d in dirs if d]
    elif sys.platform == "darwin":
        candidates += [
            "/opt/homebrew/lib/libfontconfig.1.dylib",
            "/usr/local/lib/libfontconfig.1.dylib",
            "libfontconfig.1.dylib",
        ]
    found = ctypes.util.find_library("fontconfig")
    if found:
        candidates.append(found)
    candidates += ["libfontconfig.so.1", "libfontconfig-1.dll"]
    lib = None
    for candidate in candidates:
        try:
            lib = ctypes.CDLL(candidate)
            break
        except OSError:
            continue
    if lib is None:
        return
    try:
        lib.FcInit.restype = ctypes.c_int
        lib.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.FcConfigAppFontAddFile.restype = ctypes.c_int
        lib.FcInit()
        for path in paths:
            lib.FcConfigAppFontAddFile(None, str(path).encode("utf-8"))
    except (AttributeError, OSError):
        return
    _fc_lib = lib  # keep the library (and its config) loaded


def _register_macos_fonts(*paths: Path) -> None:
    """Register the bundled faces with CoreText (Cairo's Quartz backend)."""
    import sys

    if sys.platform != "darwin":
        return
    try:
        import ctypes

        cf = ctypes.CDLL(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
        ct = ctypes.CDLL("/System/Library/Frameworks/CoreText.framework/CoreText")
        cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32,
        ]
        cf.CFURLCreateWithFileSystemPath.restype = ctypes.c_void_p
        cf.CFURLCreateWithFileSystemPath.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long, ctypes.c_bool,
        ]
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        ct.CTFontManagerRegisterFontsForURL.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
        ]
        ct.CTFontManagerRegisterFontsForURL.restype = ctypes.c_bool
        kCFStringEncodingUTF8 = 0x08000100
        kCFURLPOSIXPathStyle = 0
        kCTFontManagerScopeProcess = 1
        for path in paths:
            text = cf.CFStringCreateWithCString(
                None, str(path).encode("utf-8"), kCFStringEncodingUTF8
            )
            if not text:
                continue
            url = cf.CFURLCreateWithFileSystemPath(
                None, text, kCFURLPOSIXPathStyle, False
            )
            if url:
                ct.CTFontManagerRegisterFontsForURL(
                    url, kCTFontManagerScopeProcess, None
                )
                cf.CFRelease(url)
            cf.CFRelease(text)
    except (AttributeError, OSError):
        pass
