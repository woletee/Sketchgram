"""Compare a rendered PNG with the committed file without dumping the bytes."""

import struct
import zlib


def assert_same_png(fresh: bytes, committed: bytes, label: str) -> None:
    """Fail fast. Pytest's default bytes diff of a figure takes tens of minutes.

    The committed files were rendered as hinted text; PNGs now draw
    glyph outlines (see FontBook.outline_path), which antialias
    slightly differently, and each platform's Cairo differs a little
    more. Measured outline-vs-committed across all 12 figures: mean
    pixel diff <= 1.10, <= 1.35% of channels differing by >16. A wrong
    (fallback) font measured mean >= 2.4 on the same figures, so the
    bounds below pass rasterisation noise and still catch that.
    """
    if fresh == committed:
        return
    fw, fh = _size(fresh)
    cw, ch = _size(committed)
    stats = _pixel_stats(fresh, committed) if (fw, fh) == (cw, ch) else None
    if stats is not None and stats[0] < 1.6 and stats[1] < 0.02:
        return
    detail = f", mean pixel diff {stats[0]:.3f}, {stats[1]:.2%} pixels differ" if stats else ""
    raise AssertionError(
        f"{label}: rendered {fw}x{fh} ({len(fresh)} bytes), "
        f"committed {cw}x{ch} ({len(committed)} bytes){detail}"
    )


def _size(png: bytes) -> tuple[int, int]:
    if len(png) < 24 or png[12:16] != b"IHDR":
        return (0, 0)
    width = int.from_bytes(png[16:20], "big")
    height = int.from_bytes(png[20:24], "big")
    return width, height


def _pixel_stats(a: bytes, b: bytes):
    try:
        pa, ca = _decode(a)
        pb, cb = _decode(b)
    except (ValueError, zlib.error, struct.error):
        return None
    if ca != cb or len(pa) != len(pb) or not pa:
        return None
    total = 0
    differing = 0
    for x, y in zip(pa, pb):
        d = abs(x - y)
        total += d
        if d > 16:
            differing += 1
    return total / len(pa), differing / len(pa)


def _decode(png: bytes) -> tuple[bytes, int]:
    """Decode an 8-bit RGB/RGBA PNG to raw scanlines (no filters)."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    width = height = channels = None
    idat = b""
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        kind = png[pos + 4 : pos + 8]
        data = png[pos + 8 : pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, color = struct.unpack(">IIBB", data[:10])
            if depth != 8 or color not in (2, 6):
                raise ValueError(f"unsupported PNG depth={depth} color={color}")
            channels = 3 if color == 2 else 4
        elif kind == b"IDAT":
            idat += data
        elif kind == b"IEND":
            break
        pos += 12 + length
    if width is None or channels is None:
        raise ValueError("missing IHDR")
    raw = zlib.decompress(idat)
    stride = width * channels
    out = bytearray()
    prev = bytearray(stride)
    offset = 0
    for _ in range(height):
        filt = raw[offset]
        line = bytearray(raw[offset + 1 : offset + 1 + stride])
        offset += 1 + stride
        if filt == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + (left + prev[i]) // 2) & 0xFF
        elif filt == 4:
            for i in range(stride):
                a_ = line[i - channels] if i >= channels else 0
                b_ = prev[i]
                c_ = prev[i - channels] if i >= channels else 0
                p = a_ + b_ - c_
                pa, pb, pc = abs(p - a_), abs(p - b_), abs(p - c_)
                pred = a_ if (pa <= pb and pa <= pc) else (b_ if pb <= pc else c_)
                line[i] = (line[i] + pred) & 0xFF
        elif filt != 0:
            raise ValueError(f"bad filter {filt}")
        out += line
        prev = line
    return bytes(out), channels
