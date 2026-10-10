"""Compare a rendered PNG with the committed file without dumping the bytes."""


def assert_same_png(fresh: bytes, committed: bytes, label: str) -> None:
    """Fail fast. Pytest's default bytes diff of a figure takes tens of minutes."""
    if fresh == committed:
        return
    fw, fh = _size(fresh)
    cw, ch = _size(committed)
    raise AssertionError(
        f"{label}: rendered {fw}x{fh} ({len(fresh)} bytes), "
        f"committed {cw}x{ch} ({len(committed)} bytes)"
    )


def _size(png: bytes) -> tuple[int, int]:
    if len(png) < 24 or png[12:16] != b"IHDR":
        return (0, 0)
    width = int.from_bytes(png[16:20], "big")
    height = int.from_bytes(png[20:24], "big")
    return width, height
