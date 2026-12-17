"""Hand-drawn primitives, generalised from the stage-1 sketch scripts.

The original helpers closed over a global rng, a global output list and a
global clip counter. Here those live on `Draw`, seeded per render, so two
calls with the same seed produce the same SVG and renders do not interfere.
"""

from __future__ import annotations

import math
import random
from xml.sax.saxutils import escape

from sketchgram.fonts import FontBook


def coord(value: float, places: int = 1) -> str:
    """A decimal that stays put when the value wobbles by one ulp.

    Python 3.12 sums floats more carefully than 3.11, so the same layout can
    land just below or just above a rounding boundary. Nudge by much more than
    an ulp and much less than one decimal, then round half away from zero.
    """
    scale = 10 ** places
    sign = 1.0 if value >= 0 else -1.0
    snapped = math.floor(abs(value) * scale + 0.5 + 1e-4)
    return f"{sign * snapped / scale:.{places}f}"


class Draw:
    def __init__(self, seed: int, fonts: FontBook, primary: str, text_as_paths: bool = False) -> None:
        self.text_as_paths = text_as_paths
        self.rng = random.Random(seed)
        self.fonts = fonts
        self.primary = primary
        self.out: list[str] = []
        self._clip = 0

    def add(self, fragment: str) -> None:
        self.out.append(fragment)

    def svg(self) -> str:
        return "\n".join(self.out)

    # ------------------------------------------------------------------ geometry
    def _smooth(self, pts: list[tuple[float, float]], closed: bool = False) -> str:
        """Catmull-Rom through pts -> cubic bezier path string."""
        if closed:
            pts = pts + pts[:3]
        if len(pts) < 2:
            return f"M{coord(pts[0][0])},{coord(pts[0][1])}" if pts else ""
        d = f"M{coord(pts[0][0])},{coord(pts[0][1])}"
        n = len(pts)
        for i in range(n - 1):
            p0 = pts[i - 1] if i > 0 else pts[0]
            p1, p2 = pts[i], pts[i + 1]
            p3 = pts[i + 2] if i + 2 < n else p2
            c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
            c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
            d += (
                f" C{coord(c1[0])},{coord(c1[1])} {coord(c2[0])},{coord(c2[1])} "
                f"{coord(p2[0])},{coord(p2[1])}"
            )
        return d

    def _jit(self, pts: list[tuple[float, float]], amp: float) -> list[tuple[float, float]]:
        return [(x + self.rng.uniform(-amp, amp), y + self.rng.uniform(-amp, amp)) for x, y in pts]

    def _rrect_pts(
        self, x: float, y: float, w: float, h: float, r: float, step: float = 34
    ) -> list[tuple[float, float]]:
        r = max(2.0, min(r, w / 2 - 1, h / 2 - 1))
        pts: list[tuple[float, float]] = []

        def edge(ax: float, ay: float, bx: float, by: float) -> None:
            n = max(1, int(math.hypot(bx - ax, by - ay) / step))
            for k in range(n):
                t = k / n
                pts.append((ax + (bx - ax) * t, ay + (by - ay) * t))

        def corner(cx: float, cy: float, a0: float) -> None:
            for k in range(3):
                a = math.radians(a0 + 45 * k)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))

        edge(x + r, y, x + w - r, y)
        corner(x + w - r, y + r, -90)
        edge(x + w, y + r, x + w, y + h - r)
        corner(x + w - r, y + h - r, 0)
        edge(x + w - r, y + h, x + r, y + h)
        corner(x + r, y + h - r, 90)
        edge(x, y + h - r, x, y + r)
        corner(x + r, y + r, 180)
        return pts

    def _rrect_clean(self, x: float, y: float, w: float, h: float, r: float) -> str:
        r = max(2.0, min(r, w / 2 - 1, h / 2 - 1))
        return (
            f"M{coord(x + r)},{coord(y)} H{coord(x + w - r)} "
            f"A{coord(r)},{coord(r)} 0 0 1 {coord(x + w)},{coord(y + r)} V{coord(y + h - r)} "
            f"A{coord(r)},{coord(r)} 0 0 1 {coord(x + w - r)},{coord(y + h)} "
            f"H{coord(x + r)} A{coord(r)},{coord(r)} 0 0 1 {coord(x)},{coord(y + h - r)} "
            f"V{coord(y + r)} A{coord(r)},{coord(r)} 0 0 1 {coord(x + r)},{coord(y)} Z"
        )

    def _stroke(
        self, d: str, color: str, sw: float, dash: str | None = None, opacity: float = 1.0
    ) -> None:
        if not d:
            return
        da = f' stroke-dasharray="{dash}"' if dash else ""
        op = f' stroke-opacity="{coord(opacity, 2)}"' if opacity < 1 else ""
        self.add(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{coord(sw, 2)}" '
            f'stroke-linecap="round" stroke-linejoin="round"{da}{op}/>'
        )

    def _hachure(
        self,
        clean_d: str,
        x: float,
        y: float,
        w: float,
        h: float,
        color: str,
        gap: float = 7.5,
        angle: float = -42,
    ) -> None:
        self._clip += 1
        cid = f"clip{self._clip}"
        self.add(f'<clipPath id="{cid}"><path d="{clean_d}"/></clipPath>')
        self.add(f'<g clip-path="url(#{cid})">')
        t = math.tan(math.radians(angle))
        span = w + h
        k = -h
        while k < span:
            x1, y1 = x + k, y + h
            x2, y2 = x + k - h * t, y
            mx = (x1 + x2) / 2 + self.rng.uniform(-1.5, 1.5)
            my = (y1 + y2) / 2 + self.rng.uniform(-1.5, 1.5)
            self.add(
                f'<path d="M{coord(x1)},{coord(y1 + 2)} Q{coord(mx)},{coord(my)} {coord(x2)},{coord(y2 - 2)}" '
                f'fill="none" stroke="{color}" stroke-width="1.35" stroke-linecap="round" '
                f'stroke-opacity="0.75"/>'
            )
            k += gap + self.rng.uniform(-0.8, 0.8)
        self.add("</g>")

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str,
        stroke: str,
        rx: float = 8,
        sw: float = 1.6,
        dash: str | None = None,
        extra: str = "",
        hatch: bool = False,
    ) -> None:
        del extra  # kept so the original call shape still reads clearly
        if w <= 4 or h <= 4:
            return
        if sw == 0:  # plain page background
            self.add(
                f'<rect x="{coord(x)}" y="{coord(y)}" width="{coord(w)}" height="{coord(h)}" fill="{fill}"/>'
            )
            return
        clean = self._rrect_clean(x, y, w, h, rx + 2)
        if hatch:
            self.add(f'<path d="{clean}" fill="{fill}" fill-opacity="0.45"/>')
            self._hachure(clean, x, y, w, h, _fill_darker(fill))
        else:
            self.add(f'<path d="{clean}" fill="{fill}"/>')
        amp = 1.1 if min(w, h) < 120 else 1.7
        pts = self._rrect_pts(x, y, w, h, rx + 2)
        if len(pts) < 4:
            return
        for k, opac in ((0, 1.0), (1, 0.55)):
            start = self.rng.randrange(len(pts))
            ring = pts[start:] + pts[:start]
            jp = self._jit(ring, amp)
            jp = jp + [(jp[0][0] + self.rng.uniform(2, 6), jp[0][1] + self.rng.uniform(-2, 2))]
            self._stroke(self._smooth(jp), stroke, sw + (0.3 if k == 0 else -0.2), dash, opac)

    # ------------------------------------------------------------------ text
    def text(
        self,
        x: float,
        y: float,
        s: str,
        size: float = 14,
        anchor: str = "middle",
        weight: str = "normal",
        fill: str = "#222",
        family: str | None = None,
        style: str = "normal",
        spacing: float = 0,
    ) -> None:
        del style, spacing  # hand faces have one weight and no tracking
        primary = family or self.primary
        s = self.fonts.normalize(s, primary)
        if s == "":
            return
        runs: list[list[str]] = []
        for ch in s:
            fam = self.fonts.font_for(ch, primary)
            if runs and runs[-1][0] == fam:
                runs[-1][1] += ch
            else:
                runs.append([fam, ch])
        widths = [self.fonts.width(run[1], run[0], size) for run in runs]
        total = sum(widths)
        if anchor == "middle":
            x0 = x - total / 2
        elif anchor == "end":
            x0 = x - total
        else:
            x0 = x
        for (fam, chunk), w in zip(runs, widths):
            # hand fonts have one weight: "bold" traces the same glyphs with a marker stroke
            bold = (
                f' stroke="{fill}" stroke-width="{coord(size * 0.05, 2)}" stroke-linejoin="round"'
                if weight == "bold"
                else ""
            )
            if self.text_as_paths:
                d, upm = self.fonts.outline_path(chunk, fam)
                if d:
                    scale = size / upm
                    stroke = (
                        f' stroke="{fill}" stroke-width="{coord(upm * 0.05, 2)}"'
                        ' stroke-linejoin="round"'
                        if weight == "bold"
                        else ""
                    )
                    self.add(
                        f'<path transform="translate({coord(x0, 2)} {coord(y, 2)}) '
                        f'scale({scale:.6f} {-scale:.6f})" d="{d}" fill="{fill}"{stroke}/>'
                    )
            else:
                self.add(
                    f'<text x="{coord(x0)}" y="{coord(y)}" font-family="{chr(39) + fam + chr(39)}" '
                    f'font-size="{coord(size)}" fill="{fill}"{bold} xml:space="preserve">'
                    f"{escape(chunk)}</text>"
                )
            x0 += w

    def lines(
        self,
        x: float,
        y: float,
        rows: list,
        size: float = 14,
        gap: float | None = None,
        anchor: str = "middle",
        **kw,
    ) -> None:
        gap = gap or size * 1.35
        for i, row in enumerate(rows):
            if isinstance(row, tuple):
                s, extra = row
                opts = {"size": size, "anchor": anchor, **kw, **extra}
                self.text(x, y + i * gap, s, **opts)
            else:
                self.text(x, y + i * gap, row, size=size, anchor=anchor, **kw)

    def title(self, x: float, y: float, s: str, color: str = "#555", size: float = 13) -> None:
        self.text(x, y, s, size=size * 1.12, anchor="start", fill=color)

    # ------------------------------------------------------------------ arrows
    def _parse(self, d: str) -> list[tuple]:
        tok = d.replace(",", " ").replace("M", " M ").replace("L", " L ").replace("C", " C ").split()
        segs: list[tuple] = []
        cur = None
        i = 0
        while i < len(tok):
            t = tok[i]
            if t == "M":
                cur = (float(tok[i + 1]), float(tok[i + 2]))
                i += 3
            elif t == "L":
                p = (float(tok[i + 1]), float(tok[i + 2]))
                segs.append(("L", cur, p))
                cur = p
                i += 3
            elif t == "C":
                c1 = (float(tok[i + 1]), float(tok[i + 2]))
                c2 = (float(tok[i + 3]), float(tok[i + 4]))
                p = (float(tok[i + 5]), float(tok[i + 6]))
                segs.append(("C", cur, c1, c2, p))
                cur = p
                i += 7
            else:
                raise ValueError(d)
        return segs

    def _sample(self, segs: list[tuple]) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for s in segs:
            if s[0] == "L":
                (ax, ay), (bx, by) = s[1], s[2]
                n = max(2, int(math.hypot(bx - ax, by - ay) / 45) + 1)
                nx, ny = -(by - ay), (bx - ax)
                ln = math.hypot(nx, ny) or 1
                bow = self.rng.uniform(-1, 1) * min(4.0, math.hypot(bx - ax, by - ay) * 0.015)
                for k in range(n + 1):
                    t = k / n
                    b = bow * math.sin(math.pi * t)
                    pts.append((ax + (bx - ax) * t + nx / ln * b, ay + (by - ay) * t + ny / ln * b))
            else:
                p0, c1, c2, p3 = s[1:]
                for k in range(17):
                    t = k / 16
                    mt = 1 - t
                    pts.append(
                        (
                            mt**3 * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t**3 * p3[0],
                            mt**3 * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t**3 * p3[1],
                        )
                    )
        clean = [pts[0]]
        for p in pts[1:]:
            if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.5:
                clean.append(p)
        return clean

    def path(
        self,
        d: str,
        color: str = "#777",
        sw: float = 1.8,
        dash: str | None = None,
        marker: str | None = "arrow-gray",
    ) -> None:
        segs = self._parse(d)
        if not segs:
            return
        pts = self._sample(segs)
        if len(pts) < 2:
            return
        inner = [pts[0]] + self._jit(pts[1:-1], 0.9) + [pts[-1]]
        self._stroke(self._smooth(inner), color, sw + 0.2, dash)
        if not dash:
            self._stroke(
                self._smooth([pts[0]] + self._jit(pts[1:-1], 1.4) + [pts[-1]]),
                color,
                max(0.8, sw - 0.8),
                None,
                0.45,
            )
        if marker:
            (ax, ay), (bx, by) = pts[-2], pts[-1]
            ang = math.atan2(by - ay, bx - ax)
            length = 11 + sw * 1.5
            for side in (-1, 1):
                a = ang + math.pi + side * math.radians(27 + self.rng.uniform(-3, 3))
                ex, ey = bx + length * math.cos(a), by + length * math.sin(a)
                mx = (bx + ex) / 2 + self.rng.uniform(-0.8, 0.8)
                my = (by + ey) / 2 + self.rng.uniform(-0.8, 0.8)
                self._stroke(
                    f"M{coord(bx)},{coord(by)} Q{coord(mx)},{coord(my)} {coord(ex)},{coord(ey)}",
                    color,
                    sw + 0.3,
                )

    def _rough_circle(
        self, cx: float, cy: float, r: float, stroke: str, sw: float = 1.8, dash: str | None = None
    ) -> None:
        for k, opac in ((0, 1.0), (1, 0.55)):
            a0 = self.rng.uniform(0, 2 * math.pi)
            pts = [
                (
                    cx + (r + self.rng.uniform(-1.2, 1.2)) * math.cos(a0 + 2 * math.pi * i / 14),
                    cy + (r + self.rng.uniform(-1.2, 1.2)) * math.sin(a0 + 2 * math.pi * i / 14),
                )
                for i in range(16)
            ]
            self._stroke(self._smooth(pts), stroke, sw if k == 0 else sw - 0.6, dash, opac)

    def circle_label(
        self,
        cx: float,
        cy: float,
        r: float,
        s: str,
        stroke: str,
        fill: str = "#fff",
        size: float = 14,
        color: str | None = None,
        weight: str = "bold",
    ) -> None:
        self.add(f'<circle cx="{coord(cx)}" cy="{coord(cy)}" r="{coord(r)}" fill="{fill}"/>')
        self._rough_circle(cx, cy, r, stroke)
        self.text(cx, cy + size * 0.36, s, size=size, weight=weight, fill=color or stroke)

    def star(self, cx: float, cy: float, r: float, color: str) -> None:
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        pts = self._jit(pts, 0.8)
        d = "M" + " L".join(f"{coord(x)},{coord(y)}" for x, y in pts + pts[:2])
        self.add(
            f'<path d="{d}" fill="#ffe7a3" stroke="{color}" stroke-width="1.8" stroke-linejoin="round"/>'
        )


def _fill_darker(hex_: str) -> str:
    r, g, b = (int(hex_[i : i + 2], 16) for i in (1, 3, 5))
    f = 0.72
    return f"#{int(r * f):02x}{int(g * f):02x}{int(b * f):02x}"
