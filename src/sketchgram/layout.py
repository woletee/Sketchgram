"""Place groups, blocks, notes and arrows. Coordinates come from the spec, not the pen."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import SimpleNamespace

from sketchgram.draw import coord
from sketchgram.fonts import FontBook
from sketchgram.palettes import INK, MUTED, PALETTES, WARN, palette
from sketchgram.spec import Arrow, Block, Diagram, Group, Note, TextLine

_METRICS = {
    "small": dict(
        small=14, text=15, name=17, section=16, title=22,
        bar_h=168, bar_min=54, bar_w=36, gap=16, vgap=16, grid_gap=16,
        pad_x=14, pad_y=12, input_w=188, input_h=68, card_min=148,
        circle_r=13, margin=22, line_gap=22,
    ),
    "medium": dict(
        small=17, text=18, name=20, section=19, title=26,
        bar_h=220, bar_min=68, bar_w=46, gap=22, vgap=22, grid_gap=20,
        pad_x=18, pad_y=14, input_w=230, input_h=84, card_min=180,
        circle_r=15, margin=26, line_gap=30,
    ),
    "large": dict(
        small=21, text=22, name=25, section=23, title=31,
        bar_h=280, bar_min=88, bar_w=54, gap=32, vgap=32, grid_gap=22,
        pad_x=22, pad_y=16, input_w=275, input_h=100, card_min=220,
        circle_r=17, margin=28, line_gap=40,
    ),
}


def _metrics(name: str) -> SimpleNamespace:
    return SimpleNamespace(**_METRICS[name])


@dataclass
class Label:
    x: float
    y: float
    text: str
    size: float
    anchor: str = "middle"
    weight: str = "normal"
    fill: str = INK
    rotate: float | None = None
    pivot: tuple[float, float] | None = None
    halo: bool = False


@dataclass
class Chip:
    x: float
    y: float
    w: float
    h: float
    fill: str
    stroke: str
    dash: str | None
    label: str
    label_size: float


@dataclass
class Box:
    id: str
    kind: str
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    fill: str = "#ffffff"
    stroke: str = "#888888"
    sw: float = 1.6
    rx: float = 8.0
    dash: str | None = None
    hatch: bool = False
    frame: bool = True
    labels: list[Label] = field(default_factory=list)
    chips: list[Chip] = field(default_factory=list)
    above: float = 0.0
    below: float = 0.0
    label_lines: list[str] = field(default_factory=list)
    sub_lines: list[str] = field(default_factory=list)
    rotate: float | None = None
    pivot: tuple[float, float] | None = None
    source: object | None = None
    paint: dict[str, str] | None = None

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h


@dataclass
class Item:
    box: Box
    children: list[Box]
    row: int = 0
    col: int = 0
    colspan: int = 1
    rowspan: int = 1
    halign: str = "start"
    valign: str | None = None
    fill_cell: bool = False


@dataclass
class Routed:
    d: str
    color: str
    sw: float
    dash: str | None
    marker: str | None
    label: Label | None = None


@dataclass
class Scene:
    width: int
    height: int
    background: str
    seed: int
    primary: str
    star: tuple[float, float, float] | None
    badge: Box | None
    frames: list[Box]
    blocks: list[Box]
    notes: list[Box]
    arrows: list[Routed]
    labels: list[Label]


def layout_diagram(diagram: Diagram, fonts: FontBook) -> Scene:
    m = _metrics(diagram.style.text_size)
    primary = fonts.family(diagram.style.font)
    pal = palette(diagram.style.palette)
    items: list[Item] = []
    for group in diagram.groups:
        items.append(_measure_group(group, m, fonts, primary, pal))
    floating: list[Box] = []
    for index, note in enumerate(diagram.notes):
        box = _measure_note(note, index, m, fonts, primary, pal)
        if note.attach:
            floating.append(box)
        else:
            items.append(Item(
                box=box,
                children=[],
                row=note.row if note.row is not None else -1,
                col=note.col if note.col is not None else -1,
                colspan=note.colspan,
                rowspan=note.rowspan,
                halign=note.halign,
                valign=note.valign,
                fill_cell=note.fill_cell,
            ))
    _assign_cells(items)
    _place_grid(items, m)
    nodes = _index(items)
    _place_floating(floating, nodes, m)
    _separate_floating(floating, items)
    header = _header_height(diagram, m)
    _shift_into_margin(items, floating, m, header)
    nodes = _index(items)
    for box in floating:
        nodes[box.id] = box
    _emit_labels(items, floating, m, fonts, primary, pal)
    frames = [it.box for it in items if it.box.kind == "group"]
    blocks = [child for it in items for child in it.children]
    notes = [it.box for it in items if it.box.kind != "group"] + floating
    arrows = _route(diagram.arrows, nodes, frames + blocks + notes, m, fonts, primary)
    _fit_arrows(items, floating, arrows, m, header, fonts, primary)
    _fit_labels(items, floating, arrows, m, header, fonts, primary)
    frames = [it.box for it in items if it.box.kind == "group"]
    blocks = [child for it in items for child in it.children]
    notes = [it.box for it in items if it.box.kind != "group"] + floating
    star, title_labels, badge, width, height = _chrome(
        diagram, m, fonts, primary, frames + blocks + notes, header, arrows
    )
    return Scene(
        width=width,
        height=height,
        background=diagram.style.background,
        seed=diagram.style.seed,
        primary=primary,
        star=star,
        badge=badge,
        frames=frames,
        blocks=blocks,
        notes=notes,
        arrows=arrows,
        labels=title_labels,
    )


# ---------------------------------------------------------------- measurement
def _above(n_lines: int, m: SimpleNamespace) -> float:
    if n_lines <= 0:
        return 0.0
    return 12 + m.name * 0.92 + (n_lines - 1) * (m.name + 6)


def _below(n_lines: int, m: SimpleNamespace) -> float:
    if n_lines <= 0:
        return 0.0
    gap = m.small + 8
    last = m.small * 0.95 + (n_lines - 1) * gap
    return last + m.small * 0.35


def _line_tuple(line: str | TextLine, size: str, weight: str, fill: str) -> tuple[str, str, str, str]:
    if isinstance(line, str):
        return line, size, weight, fill
    return line.text, line.size or size, line.weight, line.fill or fill


def _paint(token: str | None, swatch: dict[str, str] | None) -> str:
    if token in (None, "", "ink"):
        return INK
    if token == "muted":
        return MUTED
    if token == "warn":
        return WARN
    if token == "dark":
        return swatch["dark"] if swatch else INK
    if token in PALETTES["pastel"]:
        return PALETTES["pastel"][token]["dark"]
    return token


def _text_size(token: str, m: SimpleNamespace) -> float:
    return {"small": m.small, "text": m.text, "name": m.name, "section": m.section, "title": m.title}[token]


def _widest(lines: list[tuple[str, str, str, str]], fonts: FontBook, primary: str, m: SimpleNamespace) -> float:
    if not lines:
        return 0.0
    return max(fonts.measure(text, primary, _text_size(size, m)) for text, size, _w, _f in lines)


def _split_body(text: str | None) -> list[str]:
    if not text:
        return []
    return text.splitlines() or [text]


def _wrap_line(
    text: str, fonts: FontBook, primary: str, size: float, max_width: float
) -> list[str]:
    """Greedy word wrap; a single over-long word breaks by character."""
    if fonts.measure(text, primary, size) <= max_width:
        return [text]
    lines: list[str] = []
    current = ""
    for word in text.split():
        pieces = [word]
        if fonts.measure(word, primary, size) > max_width:
            pieces = []
            chunk = ""
            for ch in word:
                if chunk and fonts.measure(chunk + ch, primary, size) > max_width:
                    pieces.append(chunk)
                    chunk = ch
                else:
                    chunk += ch
            if chunk:
                pieces.append(chunk)
        for piece in pieces:
            trial = f"{current} {piece}" if current else piece
            if current and fonts.measure(trial, primary, size) > max_width:
                lines.append(current)
                current = piece
            else:
                current = trial
    if current:
        lines.append(current)
    return lines or [text]


def _caption_lines(
    text: str | None,
    fonts: FontBook,
    primary: str,
    size: float,
    max_width: float,
) -> list[str]:
    """Outside captions (bar/card labels, subs), wrapped so they stay on the page."""
    lines: list[str] = []
    for line in _split_body(text):
        lines.extend(_wrap_line(line, fonts, primary, size, max_width))
    return lines


def _caption_max(m: SimpleNamespace, body_w: float = 0.0) -> float:
    return max(m.card_min * 1.7, body_w)


def _measure_block(block: Block, group: Group, m: SimpleNamespace, fonts: FontBook, primary: str, pal: dict) -> Box:
    swatch = pal[group.color]
    kind = block.kind
    if kind in ("circle", "input"):
        dashed = bool(block.dashed)
    else:
        dashed = group.dashed if block.dashed is None else block.dashed
    hatch = (kind == "bar") if block.hatch is None else block.hatch
    sub_lines = _split_body(block.sub)
    label_lines: list[str] = []
    mul = block.width or 1.0
    fill, stroke, sw, rx = swatch["fill"], swatch["stroke"], 1.6, 8.0
    above = below = 0.0

    if kind == "bar":
        body_w = max(30.0, m.bar_w * mul)
        body_h = max(m.bar_min, m.bar_h * block.shrink)
        label_lines = _caption_lines(block.label, fonts, primary, m.name, _caption_max(m, body_w))
        sub_lines = _caption_lines(block.sub, fonts, primary, m.small, _caption_max(m, body_w))
        above = _above(len(label_lines), m)
        below = _below(len(sub_lines), m)
        rx = 8
    elif kind == "card":
        lines = [_line_tuple(ln, "text", "normal", "ink") for ln in block.lines]
        body_w = max(m.card_min * mul, _widest(lines, fonts, primary, m) + 36)
        n = max(1, len(lines))
        body_h = 36 + _text_size("text", m) + (n - 1) * m.line_gap
        label_lines = _caption_lines(block.label, fonts, primary, m.name, _caption_max(m, body_w))
        sub_lines = _caption_lines(block.sub, fonts, primary, m.small, _caption_max(m, body_w))
        above = _above(len(label_lines), m)
        below = _below(len(sub_lines), m)
        rx = 12
        hatch = False
    elif kind == "panel":
        lines = []
        if block.label:
            lines.append((block.label, "name", "bold", "dark"))
        lines.extend(_line_tuple(ln, "text", "normal", "ink") for ln in block.lines)
        body_w = max(m.card_min * 1.15 * mul, _widest(lines, fonts, primary, m) + 40)
        n = max(1, len(lines))
        body_h = 32 + n * m.line_gap
        fill, stroke, rx, sw = swatch["bg"], swatch["stroke"], 14, 2.0
        hatch = False
    elif kind == "input":
        gray = pal["gray"]
        lines = [(block.label or "", "name", "bold", "ink")]
        lines.extend((ln, "small", "normal", "muted") for ln in sub_lines)
        body_w = max(m.input_w * mul, _widest(lines, fonts, primary, m) + 32)
        body_h = max(m.input_h, 28 + len(lines) * (m.small + 10))
        fill, stroke, rx = gray["fill"], gray["stroke"], 12
        hatch = False
    elif kind == "latent":
        lines = []
        if block.label:
            lines.append((block.label, "name", "bold", "dark"))
        lines.extend(_line_tuple(ln, "text", "normal", "ink") for ln in block.lines)
        body_w = max(m.card_min * mul, _widest(lines, fonts, primary, m) + 36)
        n = max(2, len(lines))
        body_h = max(m.bar_h * 0.58, 28 + n * (m.line_gap * 0.92))
        fill, stroke, sw, rx = "#ffffff", swatch["dark"], 3.0 if not dashed else 2.6, 12
        sub_lines = _caption_lines(block.sub, fonts, primary, m.small, _caption_max(m, body_w))
        below = _below(len(sub_lines), m)
        hatch = False
    elif kind == "output":
        lines = [(block.label or "", "name", "bold", "dark")]
        lines.extend((ln, "small", "normal", "muted") for ln in sub_lines)
        body_w = max(m.input_w * 0.95 * mul, _widest(lines, fonts, primary, m) + 32)
        body_h = max(m.input_h * 0.92, 24 + len(lines) * (m.small + 8))
        fill, stroke, sw, rx = "#ffffff", swatch["dark"], 2.6, 12
        hatch = False
    elif kind == "circle":
        label = block.label or "+"
        size = m.name if len(label) <= 2 else m.text
        r = max(m.circle_r, fonts.measure(label, primary, size) / 2 + 10)
        body_w = body_h = r * 2
        fill, stroke, sw, rx = "#ffffff", "#777777", 1.8, r
        hatch = False
    else:
        raise ValueError(kind)

    dash = "7 5" if dashed and kind != "latent" else ("8 5" if dashed else None)
    return Box(
        id=block.id,
        kind=kind,
        w=body_w,
        h=body_h,
        fill=fill,
        stroke=stroke,
        sw=sw,
        rx=rx,
        dash=dash,
        hatch=hatch and kind == "bar",
        above=above,
        below=below,
        label_lines=label_lines,
        sub_lines=sub_lines if kind in ("bar", "card", "latent") else [],
        source=block,
        paint=swatch,
    )


def _measure_group(group: Group, m: SimpleNamespace, fonts: FontBook, primary: str, pal: dict) -> Item:
    swatch = pal[group.color]
    children = [_measure_block(b, group, m, fonts, primary, pal) for b in group.blocks]
    gap = group.gap or (m.vgap if group.flow == "column" else m.gap)
    if group.flow == "column":
        y = 0.0
        widest = 0.0
        slots: list[tuple[Box, float]] = []
        for child in children:
            slots.append((child, y))
            y += child.above + child.h + child.below + gap
            widest = max(widest, child.w)
        content_h = max(0.0, y - gap) if children else 36.0
        content_w = widest or 40.0
        for child, sy in slots:
            child.x = (content_w - child.w) / 2
            child.y = sy + child.above
        if children and _relax_captions(children, "y", fonts, primary, m):
            top = min(c.y - c.above for c in children)
            if abs(top) > 0.01:
                for child in children:
                    child.y -= top
            content_h = max(c.y + c.h + c.below for c in children)
            content_w = max(content_w, max(c.w for c in children))
    else:
        if children:
            top_ext = max(c.above + c.h / 2 for c in children)
            bot_ext = max(c.below + c.h / 2 for c in children)
        else:
            top_ext = bot_ext = 24.0
        content_h = top_ext + bot_ext
        x = 0.0
        for child in children:
            child.y = top_ext - child.h / 2
            child.x = x
            x += child.w + gap
        content_w = max(0.0, x - gap) if children else 40.0
        if _relax_captions(children, "x", fonts, primary, m):
            left = min(c.x for c in children)
            if abs(left) > 0.01:
                for child in children:
                    child.x -= left
            content_w = max(c.x + c.w for c in children)

    captions = _split_body(group.caption)
    title_h = 0.0
    if group.frame and group.label:
        title_h += m.section + 12
    if group.frame and group.sub:
        title_h += (m.section if group.sub_style == "title" else m.small) + 8
    caption_h = 0.0
    if group.frame and captions:
        caption_h = 8 + len(captions) * (m.small + 8)
    pad_x = m.pad_x if group.frame else 0.0
    # Extra air under the heading so a centred latent and its pills clear the title.
    crown = 22.0 if group.frame and (group.label or group.sub) else 0.0
    pad_top = (m.pad_y + title_h + crown) if group.frame else 0.0
    pad_bot = (m.pad_y + caption_h) if group.frame else 0.0
    for child in children:
        child.x += pad_x
        child.y += pad_top

    title_w = fonts.measure(group.label, primary, m.section) if group.frame and group.label else 0.0
    sub_size = m.section if group.sub_style == "title" else m.small
    sub_w = fonts.measure(group.sub, primary, sub_size) if group.frame and group.sub else 0.0
    cap_w = max((fonts.measure(line, primary, m.small) for line in captions), default=0.0)
    inner = max(content_w, title_w, sub_w, cap_w)
    box = Box(
        id=group.id,
        kind="group",
        w=inner + pad_x * 2,
        h=pad_top + content_h + pad_bot,
        fill=swatch["bg"],
        stroke=swatch["stroke"],
        sw=2.0 if group.dashed else 1.5,
        rx=16 if m.title >= 30 else 12,
        dash="10 7" if group.dashed else None,
        frame=group.frame,
        source=group,
        paint=swatch,
    )
    return Item(
        box=box,
        children=children,
        row=group.row if group.row is not None else -1,
        col=group.col if group.col is not None else -1,
        colspan=group.colspan,
        rowspan=group.rowspan,
        halign=group.halign,
        valign=group.valign,
        fill_cell=group.fill_cell,
    )


def _note_shape(note: Note) -> str:
    if note.shape != "auto":
        return note.shape
    if note.kind == "callout":
        return "text"
    if note.kind == "legend":
        return "legend"
    if note.kind == "loss" and note.attach and not note.text and not note.lines and not note.items:
        return "pill"
    return "card"


def _measure_note(note: Note, index: int, m: SimpleNamespace, fonts: FontBook, primary: str, pal: dict) -> Box:
    shape = _note_shape(note)
    swatch = pal[note.color] if note.color else (pal["pink"] if note.kind == "loss" else pal["gray"])
    # A leading "#" cannot match the spec id pattern, so a generated id
    # cannot overwrite a block the user named `_note0`.
    ident = note.id or f"#{index}"
    fill, stroke, sw, rx = "#ffffff", "#999999", 1.6, 12.0
    dash = "6 5" if note.dashed else None
    hatch = False

    if shape == "pill":
        label = note.label or ""
        w = fonts.measure(label, primary, m.text) + 36
        h = m.text + 22
        fill, stroke, sw, rx = swatch["fill"], swatch["stroke"], 1.6, h / 2
    elif shape == "circle":
        label = note.label or ""
        size = m.text if len(label) > 2 else m.name
        r = max(m.circle_r + 4, fonts.measure(label, primary, size) / 2 + 12)
        w = h = r * 2
        fill, stroke, sw, rx = "#ffffff", swatch["stroke"], 1.8, r
    elif shape == "text":
        rows = _callout_rows(note)
        w = max((fonts.measure(text, primary, _text_size(size, m)) for text, size, _w, _f in rows), default=20)
        h = max(m.small, len(rows) * (m.small + 8))
        fill, stroke, sw = "#ffffff", "#ffffff", 0
    elif shape == "output":
        rows = _output_rows(note)
        w = max(m.input_w * 0.9, _widest(rows, fonts, primary, m) + 36)
        h = max(m.input_h * 0.92, 20 + len(rows) * (m.small + 10))
        fill, stroke, sw, rx = "#ffffff", swatch["dark"], 2.6, 12
        if note.dashed:
            dash = "8 5"
    elif shape == "legend":
        w, h = _legend_size(note, m, fonts, primary)
        fill, stroke, sw, rx, dash = "#fbfbfb", "#bbbbbb", 1.3, 14, "5 5"
    else:
        rows = _card_rows(note)
        w = max(m.card_min, _widest(rows, fonts, primary, m) + 44)
        n = max(1, len(rows))
        h = 30 + n * m.line_gap
        if note.kind == "loss":
            fill, stroke, sw, rx = swatch["fill"], swatch["stroke"], 2.2, 14
        elif note.color:
            fill, stroke, sw = swatch["bg"], swatch["dark"], 2.2
        else:
            fill, stroke = "#ffffff", "#999999"
            if note.dashed:
                dash = "6 5"
    return Box(
        id=ident,
        kind=shape,
        w=w,
        h=h,
        fill=fill,
        stroke=stroke,
        sw=sw,
        rx=rx,
        dash=dash,
        hatch=hatch,
        frame=shape not in ("text",),
        source=note,
        paint=swatch,
    )


def _card_rows(note: Note) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    if note.label:
        fill = "warn" if note.tone == "warn" else "dark"
        rows.append((note.label, "name", "bold", fill))
    for line in _split_body(note.text):
        rows.append((line, "text", "normal", "ink"))
    for line in note.lines:
        rows.append(_line_tuple(line, "text", "normal", "ink"))
    return rows


def _callout_rows(note: Note) -> list[tuple[str, str, str, str]]:
    fill = "warn" if note.tone == "warn" else "muted"
    rows: list[tuple[str, str, str, str]] = []
    weight = "bold" if note.tone == "warn" else "normal"
    if note.label:
        rows.append((note.label, "small", weight, fill))
    for line in _split_body(note.text):
        rows.append((line, "small", weight, fill))
    for line in note.lines:
        rows.append(_line_tuple(line, "small", weight, fill))
    return rows


def _output_rows(note: Note) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    if note.label:
        rows.append((note.label, "name", "bold", "dark"))
    for line in _split_body(note.text):
        rows.append((line, "small", "normal", "muted"))
    for line in note.lines:
        rows.append(_line_tuple(line, "small", "normal", "muted"))
    return rows


def _legend_size(note: Note, m: SimpleNamespace, fonts: FontBook, primary: str) -> tuple[float, float]:
    widths = [fonts.measure(note.label or "Notes", primary, m.section)]
    y = 22 + m.section + 18
    for item in note.items:
        widths.append(fonts.measure(item.label, primary, m.name))
        y += m.name + 8
        for line in _split_body(item.text):
            widths.append(fonts.measure(line, primary, m.text) + 28)
            y += m.text + 8
        y += 12
    for line in _split_body(note.text):
        widths.append(fonts.measure(line, primary, m.text))
        y += m.text + 8
    for line in note.lines:
        text, size, _w, _f = _line_tuple(line, "text", "normal", "ink")
        widths.append(fonts.measure(text, primary, _text_size(size, m)))
        y += _text_size(size, m) + 8
    if note.footer:
        widths.append(fonts.measure(note.footer, primary, m.text))
        y += m.text + 16
    key_w, key_h = _key_size(note, m, fonts, primary, max(widths + [520]))
    widths.append(key_w)
    if note.key:
        y += key_h + 12
    return max(widths) + 48, y + 20


def _key_size(note: Note, m: SimpleNamespace, fonts: FontBook, primary: str, max_w: float) -> tuple[float, float]:
    if not note.key:
        return 0.0, 0.0
    rows = 1
    cur = 0.0
    widest = 0.0
    for key in note.key:
        entry = 42 + fonts.measure(key.label, primary, m.small) + 28
        if cur and cur + entry > max_w:
            rows += 1
            widest = max(widest, cur)
            cur = entry
        else:
            cur += entry
    widest = max(widest, cur)
    return widest, rows * 32


def _rect_hits(a: tuple[float, float, float, float], b: tuple[float, float, float, float], pad: float) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def _occupancy(box: Box, fonts: FontBook, primary: str, m: SimpleNamespace) -> list[tuple[float, float, float, float]]:
    """Body plus the captions that sit outside it. Used to keep neighbours from overlapping."""
    rects = [(box.x, box.y, box.right, box.bottom)]
    block = box.source
    if not isinstance(block, Block):
        return rects
    if box.kind in ("bar", "card") and box.label_lines:
        width = max(fonts.measure(line, primary, m.name) for line in box.label_lines)
        top = box.y - 12 - m.name * 0.82 - (len(box.label_lines) - 1) * (m.name + 6)
        height = m.name * 1.05 + (len(box.label_lines) - 1) * (m.name + 6)
        rects.append((box.cx - width / 2, top, box.cx + width / 2, top + height))
    if box.kind in ("bar", "card", "latent") and box.sub_lines:
        baseline = box.bottom + m.small * 0.95
        step = m.small + 8
        for index, line in enumerate(box.sub_lines):
            width = fonts.measure(line, primary, m.small)
            base = baseline + index * step
            top = base - m.small * 0.82
            rects.append((box.cx - width / 2, top, box.cx + width / 2, top + m.small * 1.05))
    return rects


def _relax_captions(
    children: list[Box], axis: str, fonts: FontBook, primary: str, m: SimpleNamespace
) -> bool:
    """Push later siblings along `axis` until outside captions no longer collide.

    Diagrams whose captions already clear each other are left untouched.
    """
    if len(children) < 2:
        return False
    moved = False
    for _ in range(len(children) * 4):
        rects = [_occupancy(child, fonts, primary, m) for child in children]
        shift = 0.0
        index = -1
        for i in range(len(children) - 1):
            need = 0.0
            for left in rects[i]:
                for right in rects[i + 1]:
                    if not _rect_hits(left, right, 2):
                        continue
                    if axis == "x":
                        need = max(need, left[2] + 8 - right[0])
                    else:
                        need = max(need, left[3] + 8 - right[1])
            if need > 0.4:
                shift = need
                index = i
                break
        if index < 0:
            break
        for child in children[index + 1 :]:
            if axis == "x":
                child.x += shift
            else:
                child.y += shift
        moved = True
    return moved



# ---------------------------------------------------------------- placement
def _assign_cells(items: list[Item]) -> None:
    if not items:
        return
    explicit = any(it.row >= 0 or it.col >= 0 for it in items)
    if not explicit:
        groups = [it for it in items if it.box.kind == "group"]
        notes = [it for it in items if it.box.kind != "group"]
        for index, item in enumerate(groups):
            item.row, item.col = 0, index
        if len(notes) == 1 and groups:
            notes[0].row = 1
            notes[0].col = 0
            notes[0].colspan = len(groups)
            notes[0].halign = "center"
        else:
            for index, item in enumerate(notes):
                item.row, item.col = 1 if groups else 0, index
        return
    used_bottom = 0
    for item in items:
        if item.row >= 0:
            used_bottom = max(used_bottom, item.row + item.rowspan)
    cursor = used_bottom
    for item in items:
        if item.row < 0 and item.col < 0:
            item.row = cursor
            item.col = 0
            cursor += item.rowspan
        elif item.row < 0:
            item.row = 0
        elif item.col < 0:
            item.col = 0


def _span(tracks: list[float], start: int, count: int, gap: float) -> float:
    return sum(tracks[start : start + count]) + gap * (count - 1)


def _place_grid(items: list[Item], m: SimpleNamespace) -> None:
    if not items:
        return
    rows = max(it.row + it.rowspan for it in items)
    cols = max(it.col + it.colspan for it in items)
    col_w = [0.0] * cols
    row_h = [0.0] * rows
    gap = m.grid_gap
    for item in items:
        if item.colspan == 1:
            col_w[item.col] = max(col_w[item.col], item.box.w)
        if item.rowspan == 1:
            row_h[item.row] = max(row_h[item.row], item.box.h)
    for _ in range(6):
        changed = False
        for item in items:
            if item.colspan > 1:
                have = _span(col_w, item.col, item.colspan, gap)
                if item.box.w > have + 0.5:
                    extra = (item.box.w - have) / item.colspan
                    for c in range(item.col, item.col + item.colspan):
                        col_w[c] += extra
                    changed = True
            if item.rowspan > 1:
                have = _span(row_h, item.row, item.rowspan, gap)
                if item.box.h > have + 0.5:
                    extra = (item.box.h - have) / item.rowspan
                    for r in range(item.row, item.row + item.rowspan):
                        row_h[r] += extra
                    changed = True
        if not changed:
            break

    def col_x(c: int) -> float:
        return sum(col_w[:c]) + gap * c

    def row_y(r: int) -> float:
        return sum(row_h[:r]) + gap * r

    for item in items:
        cell_x = col_x(item.col)
        cell_y = row_y(item.row)
        cell_w = _span(col_w, item.col, item.colspan, gap)
        cell_h = _span(row_h, item.row, item.rowspan, gap)
        if item.fill_cell and cell_w > item.box.w:
            item.box.w = cell_w
        valign = item.valign or ("start" if item.rowspan > 1 else "center")
        if item.fill_cell:
            dx = 0.0
        elif item.halign == "center":
            dx = (cell_w - item.box.w) / 2
        elif item.halign == "end":
            dx = cell_w - item.box.w
        else:
            dx = 0.0
        if valign == "center":
            dy = (cell_h - item.box.h) / 2
        elif valign == "end":
            dy = cell_h - item.box.h
        else:
            dy = 0.0
        _move_box(item.box, cell_x + dx, cell_y + dy)
        for child in item.children:
            _move_box(child, cell_x + dx, cell_y + dy)


def _move_box(box: Box, dx: float, dy: float) -> None:
    box.x += dx
    box.y += dy
    for label in box.labels:
        label.x += dx
        label.y += dy
        if label.pivot:
            label.pivot = (label.pivot[0] + dx, label.pivot[1] + dy)
    if box.pivot:
        box.pivot = (box.pivot[0] + dx, box.pivot[1] + dy)
    for chip in box.chips:
        chip.x += dx
        chip.y += dy


def _index(items: list[Item]) -> dict[str, Box]:
    nodes: dict[str, Box] = {}
    for item in items:
        nodes[item.box.id] = item.box
        for child in item.children:
            nodes[child.id] = child
    return nodes


def _place_floating(boxes: list[Box], nodes: dict[str, Box], m: SimpleNamespace) -> None:
    gap = max(28.0, m.grid_gap + 8)
    pending = list(boxes)
    # A note may attach to another note, so place them once their target exists.
    for _ in range(len(boxes) + 1):
        if not pending:
            return
        still: list[Box] = []
        for box in pending:
            note = box.source
            assert isinstance(note, Note)
            target = nodes.get(note.attach or "")
            if target is None:
                still.append(box)
                continue
            if note.place == "above":
                box.x = target.cx - box.w / 2
                box.y = target.y - gap - box.h
            elif note.place == "below":
                box.x = target.cx - box.w / 2
                box.y = target.bottom + gap
            elif note.place == "left":
                box.x = target.x - gap - box.w
                box.y = target.cy - box.h / 2
            else:
                box.x = target.right + gap
                box.y = target.cy - box.h / 2
            nodes[box.id] = box
        pending = still
    missing = pending[0].source.attach if pending else "?"
    raise ValueError(f"could not place note attached to {missing!r}")


def _hits(a: Box, b: Box, pad: float = 6) -> bool:
    return not (
        a.right + pad <= b.x or b.right + pad <= a.x or a.bottom + pad <= b.y or b.bottom + pad <= a.y
    )


def _separate_floating(floating: list[Box], items: list[Item]) -> None:
    # Group frames are backgrounds. Notes are allowed to sit inside them.
    others = [c for it in items for c in it.children]
    others += [it.box for it in items if it.box.kind != "group"]
    others += [b for b in floating if b.kind != "text"]
    for box in floating:
        # Callouts are short labels; shoving them aside lands them on a distant box.
        if box.kind == "text":
            continue
        note = box.source
        assert isinstance(note, Note)
        for _ in range(10):
            hit = next((other for other in others if other is not box and _hits(box, other)), None)
            if hit is None:
                break
            if note.place == "above":
                box.y = hit.y - 10 - box.h
            elif note.place == "below":
                box.y = hit.bottom + 10
            elif note.place == "left":
                box.x = hit.x - 10 - box.w
            else:
                box.x = hit.right + 10


def _header_height(diagram: Diagram, m: SimpleNamespace) -> float:
    if not (diagram.title or diagram.subtitle or diagram.badge or diagram.star):
        return 0.0
    return m.title + 26


def _shift_into_margin(items: list[Item], floating: list[Box], m: SimpleNamespace, header: float) -> None:
    boxes = [it.box for it in items] + [c for it in items for c in it.children] + floating
    if not boxes:
        return
    min_x = min(b.x for b in boxes)
    min_y = min(b.y for b in boxes)
    dx = m.margin - min_x
    dy = (m.margin + header) - min_y
    for box in boxes:
        _move_box(box, dx, dy)


def _all_content(items: list[Item], floating: list[Box]) -> list[Box]:
    return [it.box for it in items] + [c for it in items for c in it.children] + floating


# ---------------------------------------------------------------- labels
def _add(box: Box, x: float, y: float, text: str, size: float, anchor: str, weight: str, fill: str) -> None:
    if text:
        box.labels.append(Label(x, y, text, size, anchor, weight, fill))


def _emit_labels(items: list[Item], floating: list[Box], m: SimpleNamespace, fonts: FontBook, primary: str, pal: dict) -> None:
    for item in items:
        if item.box.kind == "group":
            _emit_group(item, m)
            for child in item.children:
                _emit_block(child, m)
        else:
            _emit_note(item.box, m, pal, fonts, primary)
    for box in floating:
        _emit_note(box, m, pal, fonts, primary)


def _emit_group(item: Item, m: SimpleNamespace) -> None:
    group = item.box.source
    assert isinstance(group, Group)
    box = item.box
    swatch = box.paint or {}
    if not group.frame:
        return
    y = box.y + m.pad_y + m.section
    if group.label:
        _add(box, box.x + m.pad_x, y, group.label, m.section, "start", "normal", swatch.get("dark", INK))
        y += (m.section if group.sub_style == "title" else m.small) + 10
    if group.sub:
        sub_size = m.section if group.sub_style == "title" else m.small
        sub_fill = swatch.get("dark", INK) if group.sub_style == "title" else MUTED
        _add(box, box.x + m.pad_x, y, group.sub, sub_size, "start", "normal", sub_fill)
    captions = _split_body(group.caption)
    if captions:
        base = box.bottom - m.pad_y - (len(captions) - 1) * (m.small + 8)
        for i, line in enumerate(captions):
            _add(box, box.cx, base + i * (m.small + 8), line, m.small, "middle", "normal", MUTED)


def _stack_baselines(box: Box, n: int, size: float, gap: float) -> list[float]:
    if n <= 0:
        return []
    block = size + (n - 1) * gap
    top = box.y + (box.h - block) / 2 + size * 0.78
    return [top + i * gap for i in range(n)]


def _emit_block(box: Box, m: SimpleNamespace) -> None:
    block = box.source
    assert isinstance(block, Block)
    swatch = box.paint or {}
    cx = box.cx
    if box.kind in ("bar", "card"):
        lines = box.label_lines or ([block.label] if block.label else [])
        for index, line in enumerate(lines):
            y = box.y - 12 - (len(lines) - 1 - index) * (m.name + 6)
            _add(box, cx, y, line, m.name, "middle", "bold", swatch.get("dark", INK))
        _emit_subs(box, box.sub_lines, m)
        if box.kind == "card":
            rows = [_line_tuple(ln, "text", "normal", "ink") for ln in block.lines]
            _emit_rows(box, rows, m, swatch, m.line_gap)
    elif box.kind == "panel":
        rows = []
        if block.label:
            rows.append((block.label, "name", "bold", "dark"))
        rows.extend(_line_tuple(ln, "text", "normal", "ink") for ln in block.lines)
        _emit_rows(box, rows, m, swatch, m.line_gap * 0.95)
    elif box.kind == "latent":
        rows = []
        if block.label:
            rows.append((block.label, "name", "bold", "dark"))
        rows.extend(_line_tuple(ln, "text", "normal", "ink") for ln in block.lines)
        _emit_rows(box, rows, m, swatch, m.line_gap * 0.92)
        _emit_subs(box, box.sub_lines, m)
    elif box.kind == "input":
        _emit_named_sub(box, block.label, _split_body(block.sub), m, INK)
    elif box.kind == "output":
        _emit_named_sub(box, block.label, _split_body(block.sub), m, swatch.get("dark", INK))
    elif box.kind == "circle":
        label = block.label or "+"
        size = m.name if len(label) <= 2 else m.text
        _add(box, cx, box.cy + size * 0.36, label, size, "middle", "bold", box.stroke)


def _emit_subs(box: Box, lines: list[str], m: SimpleNamespace) -> None:
    gap = m.small + 8
    y = box.bottom + m.small * 0.95
    for line in lines:
        _add(box, box.cx, y, line, m.small, "middle", "normal", "#333333")
        y += gap


def _emit_rows(box: Box, rows: list[tuple[str, str, str, str]], m: SimpleNamespace, swatch: dict, gap: float) -> None:
    if not rows:
        return
    # Use the first line's size as the block height driver; mixed sizes still step by `gap`.
    baselines = _stack_baselines(box, len(rows), _text_size(rows[0][1], m), gap)
    for (text, size, weight, fill), y in zip(rows, baselines):
        _add(box, box.cx, y, text, _text_size(size, m), "middle", weight, _paint(fill, swatch))


def _emit_rows_left(
    box: Box, rows: list[tuple[str, str, str, str]], m: SimpleNamespace, swatch: dict, gap: float
) -> None:
    y = box.y + 28
    x = box.x + 24
    for text, size, weight, fill in rows:
        _add(box, x, y, text, _text_size(size, m), "start", weight, _paint(fill, swatch))
        y += gap


def _emit_named_sub(box: Box, label: str, subs: list[str], m: SimpleNamespace, label_fill: str) -> None:
    if subs:
        _add(box, box.cx, box.cy - 4, label, m.name, "middle", "bold", label_fill)
        y = box.cy + m.small * 0.85
        for line in subs:
            _add(box, box.cx, y, line, m.small, "middle", "normal", MUTED)
            y += m.small + 4
    elif label:
        _add(box, box.cx, box.cy + m.name * 0.32, label, m.name, "middle", "bold", label_fill)


def _emit_note(box: Box, m: SimpleNamespace, pal: dict, fonts: FontBook, primary: str) -> None:
    note = box.source
    assert isinstance(note, Note)
    swatch = box.paint or pal["gray"]
    if box.kind == "pill":
        _add(box, box.cx, box.cy + m.text * 0.32, note.label or "", m.text, "middle", "bold", swatch["dark"])
    elif box.kind == "circle":
        size = m.text if len(note.label or "") > 2 else m.name
        _add(box, box.cx, box.cy + size * 0.36, note.label or "", size, "middle", "bold", swatch["stroke"])
    elif box.kind == "text":
        rows = _callout_rows(note)
        y = box.y + m.small
        for text, size, weight, fill in rows:
            _add(box, box.cx, y, text, _text_size(size, m), "middle", weight, _paint(fill, swatch))
            y += _text_size(size, m) + 6
    elif box.kind == "output":
        rows = _output_rows(note)
        _emit_rows(box, rows, m, swatch, m.small + 10)
    elif box.kind == "legend":
        _emit_legend(box, note, m, pal, fonts, primary)
    else:
        rows = _card_rows(note)
        if note.fill_cell:
            _emit_rows_left(box, rows, m, swatch, m.line_gap * 0.85)
        else:
            _emit_rows(box, rows, m, swatch, m.line_gap)


def _emit_legend(box: Box, note: Note, m: SimpleNamespace, pal: dict, fonts: FontBook, primary: str) -> None:
    x = box.x + 24
    y = box.y + 22 + m.section
    _add(box, x, y, note.label or "Notes", m.section, "start", "normal", "#444444")
    y += 18 + m.name * 0.2
    y += 8
    for item in note.items:
        _add(box, x, y, item.label, m.name, "start", "bold", INK)
        y += m.name + 8
        for line in _split_body(item.text):
            _add(box, x + 24, y, line, m.text, "start", "normal", "#333333")
            y += m.text + 8
        y += 10
    for line in _split_body(note.text):
        _add(box, x, y, line, m.text, "start", "normal", "#333333")
        y += m.text + 8
    for line in note.lines:
        text, size, weight, fill = _line_tuple(line, "text", "normal", "ink")
        _add(box, x, y, text, _text_size(size, m), "start", weight, _paint(fill, None))
        y += _text_size(size, m) + 8
    if note.footer:
        color = WARN if note.footer_color == "warn" else _paint(note.footer_color or "ink", None)
        if note.footer_color in PALETTES["pastel"]:
            color = PALETTES["pastel"][note.footer_color]["dark"]
        y += 6
        _add(box, x, y, note.footer, m.text, "start", "bold", color)
        y += m.text + 8
    if note.key:
        y = max(y + 8, box.bottom - 18 - 28)
        _emit_keys(box, note, m, pal, fonts, primary, x, y)


def _emit_keys(
    box: Box, note: Note, m: SimpleNamespace, pal: dict, fonts: FontBook, primary: str, x: float, y: float
) -> None:
    cursor = x
    row_y = y
    limit = box.right - 12
    for key in note.key:
        swatch = pal[key.color]
        chip_w, chip_h = 32.0, 22.0
        word = fonts.measure(key.label, primary, m.small)
        entry = chip_w + 10 + word + 22
        if cursor + entry > limit and cursor > x + 1:
            cursor = x
            row_y += 32
        box.chips.append(Chip(
            x=cursor,
            y=row_y - chip_h + 4,
            w=chip_w,
            h=chip_h,
            fill=swatch["fill"],
            stroke=swatch["stroke"],
            dash="6 4" if key.dashed else None,
            label=key.label,
            label_size=m.small,
        ))
        _add(box, cursor + chip_w + 10, row_y, key.label, m.small, "start", "normal", "#444444")
        cursor += entry


# ---------------------------------------------------------------- arrows
def _route(
    arrows: list[Arrow],
    nodes: dict[str, Box],
    obstacles_boxes: list[Box],
    m: SimpleNamespace,
    fonts: FontBook,
    primary: str,
) -> list[Routed]:
    plans = []
    for arrow in arrows:
        src = nodes.get(arrow.src)
        dst = nodes.get(arrow.to)
        if src is None or dst is None or src is dst:
            continue
        side_s, side_d = _sides(src, dst)
        plans.append({
            "arrow": arrow,
            "src": src,
            "dst": dst,
            "side_s": side_s,
            "side_d": side_d,
            "along_s": 0.5,
            "along_d": 0.5,
        })
    _spread(plans, "dst", "side_d", "along_d")
    _spread(plans, "src", "side_s", "along_s")
    routed: list[Routed] = []
    for plan in plans:
        arrow = plan["arrow"]
        src, dst = plan["src"], plan["dst"]
        p0 = _port(src, plan["side_s"], plan["along_s"])
        p1 = _port(dst, plan["side_d"], plan["along_d"])
        route = arrow.route
        if route == "auto":
            if abs(p0[1] - p1[1]) < 24 and abs(p0[0] - p1[0]) > 6:
                route = "straight"
            elif abs(p0[0] - p1[0]) < 24 and abs(p0[1] - p1[1]) > 6:
                route = "straight"
            else:
                route = "orthogonal"
        ignore = {id(src), id(dst)}
        obstacles = [b for b in obstacles_boxes if id(b) not in ignore and b.kind != "group" and b.kind != "text"]
        if route == "curve":
            d, mid, horiz = _curve_around(p0, p1, obstacles)
        elif route == "straight":
            d, mid, horiz = _polyline([p0, p1])
            if not _path_clear([p0, p1], obstacles):
                d, mid, horiz = _elbow(p0, p1, obstacles)
        else:
            d, mid, horiz = _elbow(p0, p1, obstacles)
        color = src.stroke
        if arrow.color:
            if arrow.color in PALETTES["pastel"]:
                color = PALETTES["pastel"][arrow.color]["stroke"]
            else:
                color = arrow.color
        if arrow.dashed and not arrow.head:
            dash = "3 4"
        elif arrow.dashed:
            dash = "7 5"
        else:
            dash = None
        label = None
        if arrow.label:
            if horiz:
                label = Label(mid[0], mid[1] - 16, arrow.label, m.small, "middle", "bold", color, halo=True)
            else:
                label = Label(mid[0] - 12, mid[1] + m.small * 0.3, arrow.label, m.small, "end", "bold", color, halo=True)
            _clear_label(label, obstacles, fonts, primary)
        routed.append(Routed(
            d=d,
            color=color,
            sw=arrow.sw or (2.2 if arrow.head else 1.6),
            dash=dash,
            marker="arrow" if arrow.head else None,
            label=label,
        ))
    return routed


def _sides(src: Box, dst: Box) -> tuple[str, str]:
    dx = dst.cx - src.cx
    dy = dst.cy - src.cy
    if abs(dx) >= abs(dy):
        return ("right", "left") if dx >= 0 else ("left", "right")
    return ("bottom", "top") if dy >= 0 else ("top", "bottom")


def _port(box: Box, side: str, along: float) -> tuple[float, float]:
    along = min(0.85, max(0.15, along))
    if side == "right":
        return (box.right + 3, box.y + box.h * along)
    if side == "left":
        return (box.x - 3, box.y + box.h * along)
    if side == "bottom":
        return (box.x + box.w * along, box.bottom + 3)
    return (box.x + box.w * along, box.y - 3)


def _spread(plans: list[dict], end: str, side_key: str, along_key: str) -> None:
    buckets: dict[tuple, list] = {}
    for plan in plans:
        buckets.setdefault((id(plan[end]), plan[side_key]), []).append(plan)
    for group in buckets.values():
        if len(group) < 2:
            continue
        group.sort(key=lambda p: (p["src"].cy + p["dst"].cy, p["src"].cx))
        n = len(group)
        for i, plan in enumerate(group):
            plan[along_key] = (i + 1) / (n + 1)


def _polyline(pts: list[tuple[float, float]]) -> tuple[str, tuple[float, float], bool]:
    cleaned = [pts[0]]
    for pt in pts[1:]:
        if abs(pt[0] - cleaned[-1][0]) > 0.4 or abs(pt[1] - cleaned[-1][1]) > 0.4:
            cleaned.append(pt)
    d = f"M{coord(cleaned[0][0])},{coord(cleaned[0][1])}"
    for pt in cleaned[1:]:
        d += f" L{coord(pt[0])},{coord(pt[1])}"
    best = -1.0
    mid = cleaned[0]
    horiz = True
    for a, b in zip(cleaned, cleaned[1:]):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if length > best:
            best = length
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            horiz = abs(b[0] - a[0]) >= abs(b[1] - a[1])
    return d, mid, horiz


def _curve(p0: tuple[float, float], p1: tuple[float, float]) -> tuple[str, tuple[float, float], bool]:
    c1 = (p0[0] + (p1[0] - p0[0]) * 0.55, p0[1])
    c2 = (p1[0] - (p1[0] - p0[0]) * 0.15, p1[1])
    return _curve_with(p0, c1, c2, p1)


def _curve_with(p0, c1, c2, p1) -> tuple[str, tuple[float, float], bool]:
    d = (
        f"M{coord(p0[0])},{coord(p0[1])} C{coord(c1[0])},{coord(c1[1])} "
        f"{coord(c2[0])},{coord(c2[1])} {coord(p1[0])},{coord(p1[1])}"
    )
    mid = _cubic(p0, c1, c2, p1, 0.5)
    return d, mid, abs(p1[0] - p0[0]) >= abs(p1[1] - p0[1])


def _curve_samples(p0, c1, c2, p1, n: int = 16) -> list[tuple[float, float]]:
    return [_cubic(p0, c1, c2, p1, i / n) for i in range(n + 1)]


def _bow_controls(p0, p1, sign: float):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    dist = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / dist, dx / dist
    # sign < 0 prefers upward; sign > 0 prefers downward.
    if (sign < 0 and ny > 0) or (sign > 0 and ny < 0):
        nx, ny = -nx, -ny
    bend = max(72.0, dist * 0.42)
    c1 = (p0[0] + dx * 0.28 + nx * bend, p0[1] + dy * 0.28 + ny * bend)
    c2 = (p0[0] + dx * 0.72 + nx * bend, p0[1] + dy * 0.72 + ny * bend)
    return c1, c2


def _curve_around(p0, p1, obstacles: list[Box]) -> tuple[str, tuple[float, float], bool]:
    """The plain curve when it misses other boxes; otherwise an arc, then an elbow."""
    c1 = (p0[0] + (p1[0] - p0[0]) * 0.55, p0[1])
    c2 = (p1[0] - (p1[0] - p0[0]) * 0.15, p1[1])
    if _path_clear(_curve_samples(p0, c1, c2, p1), obstacles):
        return _curve_with(p0, c1, c2, p1)
    for sign in (-1.0, 1.0):
        b1, b2 = _bow_controls(p0, p1, sign)
        if _path_clear(_curve_samples(p0, b1, b2, p1), obstacles):
            return _curve_with(p0, b1, b2, p1)
    return _elbow(p0, p1, obstacles)


def _cubic(p0, c1, c2, p1, t: float) -> tuple[float, float]:
    mt = 1 - t
    return (
        mt**3 * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t**3 * p1[0],
        mt**3 * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t**3 * p1[1],
    )


def _elbow(p0, p1, obstacles: list[Box]) -> tuple[str, tuple[float, float], bool]:
    prefer_x = (p0[0] + p1[0]) / 2
    prefer_y = (p0[1] + p1[1]) / 2
    for mx in _gutters(obstacles, axis="x", prefer=prefer_x):
        pts = [p0, (mx, p0[1]), (mx, p1[1]), p1]
        if _path_clear(pts, obstacles):
            return _polyline(pts)
    for my in _gutters(obstacles, axis="y", prefer=prefer_y):
        pts = [p0, (p0[0], my), (p1[0], my), p1]
        if _path_clear(pts, obstacles):
            return _polyline(pts)
    return _polyline([p0, (prefer_x, p0[1]), (prefer_x, p1[1]), p1])


def _gutters(boxes: list[Box], axis: str, prefer: float) -> list[float]:
    if axis == "x":
        edges = sorted({b.x for b in boxes} | {b.right for b in boxes})
    else:
        edges = sorted({b.y for b in boxes} | {b.bottom for b in boxes})
    mids = [prefer]
    for a, b in zip(edges, edges[1:]):
        if b - a > 16:
            mids.append((a + b) / 2)
    if edges:
        mids.append(edges[0] - 20)
        mids.append(edges[-1] + 20)
    mids.sort(key=lambda value: abs(value - prefer))
    unique: list[float] = []
    for value in mids:
        if not unique or abs(value - unique[-1]) > 3:
            unique.append(value)
    return unique


def _path_clear(pts: list[tuple[float, float]], obstacles: list[Box]) -> bool:
    cleaned = [pts[0]]
    for pt in pts[1:]:
        if abs(pt[0] - cleaned[-1][0]) > 0.4 or abs(pt[1] - cleaned[-1][1]) > 0.4:
            cleaned.append(pt)
    for a, b in zip(cleaned, cleaned[1:]):
        for box in obstacles:
            if _seg_hits_rect(a, b, box, pad=7):
                return False
    return True


def _seg_hits_rect(a, b, box: Box, pad: float) -> bool:
    x1, y1 = a
    x2, y2 = b
    rx, ry = box.x - pad, box.y - pad
    rw, rh = box.w + pad * 2, box.h + pad * 2
    dx, dy = x2 - x1, y2 - y1
    p = [-dx, dx, -dy, dy]
    q = [x1 - rx, rx + rw - x1, y1 - ry, ry + rh - y1]
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-9:
            if qi < 0:
                return False
            continue
        t = qi / pi
        if pi < 0:
            if t > u2:
                return False
            if t > u1:
                u1 = t
        else:
            if t < u1:
                return False
            if t < u2:
                u2 = t
    return True


# ---------------------------------------------------------------- title band
def _path_points(d: str) -> list[tuple[float, float]]:
    nums: list[float] = []
    cmds: list[tuple[str, int]] = []
    i, n = 0, len(d)
    while i < n:
        ch = d[i]
        if ch in "MLC":
            cmds.append((ch, len(nums)))
            i += 1
            continue
        if ch in " ,\t":
            i += 1
            continue
        j = i + 1 if ch in "+-" else i
        while j < n and (d[j].isdigit() or d[j] == "."):
            j += 1
        nums.append(float(d[i:j]))
        i = j
    pts: list[tuple[float, float]] = []
    for k, (cmd, idx) in enumerate(cmds):
        end = cmds[k + 1][1] if k + 1 < len(cmds) else len(nums)
        chunk = nums[idx:end]
        if cmd in "ML":
            pts.extend((chunk[t], chunk[t + 1]) for t in range(0, len(chunk) - 1, 2))
        elif cmd == "C" and pts:
            p0 = pts[-1]
            for t in range(0, len(chunk) - 5, 6):
                c1 = (chunk[t], chunk[t + 1])
                c2 = (chunk[t + 2], chunk[t + 3])
                p1 = (chunk[t + 4], chunk[t + 5])
                pts.extend(_cubic(p0, c1, c2, p1, s / 16) for s in range(1, 17))
                p0 = p1
    return pts


def _translate_path(d: str, dx: float, dy: float) -> str:
    if not dx and not dy:
        return d
    out: list[str] = []
    i, n = 0, len(d)
    pair = 0
    while i < n:
        ch = d[i]
        if ch in "MLC":
            out.append(ch)
            pair = 0
            i += 1
            continue
        if ch in " ,\t":
            out.append(ch)
            i += 1
            continue
        j = i + 1 if ch in "+-" else i
        while j < n and (d[j].isdigit() or d[j] == "."):
            j += 1
        value = float(d[i:j]) + (dx if pair % 2 == 0 else dy)
        out.append(coord(value))
        pair += 1
        i = j
    return "".join(out)


def _clear_label(label: Label, obstacles: list[Box], fonts: FontBook, primary: str) -> None:
    """Slide an arrow label off any box it lands on. Leave it when it is already clear."""
    base_x, base_y = label.x, label.y
    for dx, dy in (
        (0, 0),
        (0, -24), (0, 22),
        (34, -12), (-34, -12),
        (0, -46), (0, 40),
        (52, 0), (-52, 0),
    ):
        label.x = base_x + dx
        label.y = base_y + dy
        rect = _label_bounds(label, fonts, primary)
        if not any(_rect_hits(rect, (box.x, box.y, box.right, box.bottom), 3) for box in obstacles):
            return
    label.x, label.y = base_x, base_y


def _label_bounds(label: Label, fonts: FontBook, primary: str) -> tuple[float, float, float, float]:
    width = fonts.measure(label.text, primary, label.size)
    if label.anchor == "middle":
        x = label.x - width / 2
    elif label.anchor == "end":
        x = label.x - width
    else:
        x = label.x
    y = label.y - label.size * 0.85
    return x, y, x + width, y + label.size


def _arrow_extrema(arrows: list[Routed], fonts: FontBook, primary: str) -> tuple[list[float], list[float]]:
    xs: list[float] = []
    ys: list[float] = []
    for arrow in arrows:
        for x, y in _path_points(arrow.d):
            xs.append(x)
            ys.append(y)
        if arrow.label:
            x1, y1, x2, y2 = _label_bounds(arrow.label, fonts, primary)
            xs.extend((x1, x2))
            ys.extend((y1, y2))
    return xs, ys


def _fit_arrows(items, floating, arrows: list[Routed], m, header: float, fonts: FontBook, primary: str) -> None:
    """Shift the picture down or right when an arrow would leave the page.

    A no-op when every arrow already sits inside the margin, so existing
    figures keep their coordinates.
    """
    xs, ys = _arrow_extrema(arrows, fonts, primary)
    if not xs:
        return
    dx = max(0.0, m.margin - min(xs))
    dy = max(0.0, (m.margin + header) - min(ys))
    if dx < 0.4 and dy < 0.4:
        return
    for item in items:
        _move_box(item.box, dx, dy)
        for child in item.children:
            _move_box(child, dx, dy)
    for box in floating:
        _move_box(box, dx, dy)
    for index, arrow in enumerate(arrows):
        label = arrow.label
        if label is not None:
            label = Label(
                label.x + dx, label.y + dy, label.text, label.size, label.anchor,
                label.weight, label.fill, label.rotate,
                None if label.pivot is None else (label.pivot[0] + dx, label.pivot[1] + dy),
                label.halo,
            )
        arrows[index] = Routed(
            d=_translate_path(arrow.d, dx, dy),
            color=arrow.color,
            sw=arrow.sw,
            dash=arrow.dash,
            marker=arrow.marker,
            label=label,
        )


def _fit_labels(items, floating, arrows: list[Routed], m, header: float, fonts: FontBook, primary: str) -> None:
    """Shift the picture when an outside caption would leave the page.

    Bar/card labels and subs are centred on their block, so a long one on
    the first block used to run off the left edge: nothing counted the
    caption when the group was measured. Wrapping bounds the width; this
    keeps whatever remains inside the margin. A no-op when every caption
    already fits, so existing figures keep their coordinates.
    """
    labels = [label for box in _all_content(items, floating) for label in box.labels]
    if not labels:
        return
    bounds = [_label_bounds(label, fonts, primary) for label in labels]
    dx = max(0.0, m.margin - min(b[0] for b in bounds))
    dy = max(0.0, (m.margin + header) - min(b[1] for b in bounds))
    if dx < 0.4 and dy < 0.4:
        return
    for item in items:
        _move_box(item.box, dx, dy)
        for child in item.children:
            _move_box(child, dx, dy)
    for box in floating:
        _move_box(box, dx, dy)
    for index, arrow in enumerate(arrows):
        label = arrow.label
        if label is not None:
            label = Label(
                label.x + dx, label.y + dy, label.text, label.size, label.anchor,
                label.weight, label.fill, label.rotate,
                None if label.pivot is None else (label.pivot[0] + dx, label.pivot[1] + dy),
                label.halo,
            )
        arrows[index] = Routed(
            d=_translate_path(arrow.d, dx, dy),
            color=arrow.color,
            sw=arrow.sw,
            dash=arrow.dash,
            marker=arrow.marker,
            label=label,
        )


def _chrome(diagram, m, fonts, primary, boxes, header, arrows: list[Routed] | None = None):
    del header
    margin = m.margin
    title = diagram.title or ""
    title_w = fonts.measure(title, primary, m.title) if title else 0.0
    star_w = (m.title * 0.9 + 28) if diagram.star and title else 0.0
    sub_w = fonts.measure(diagram.subtitle, primary, m.text) + 18 if diagram.subtitle else 0.0
    badge_w = fonts.measure(diagram.badge, primary, m.name) + 48 if diagram.badge else 0.0
    extra_r = extra_b = 0.0
    for box in boxes:
        for label in box.labels:
            _x1, _y1, x2, y2 = _label_bounds(label, fonts, primary)
            extra_r = max(extra_r, x2)
            extra_b = max(extra_b, y2)
    if arrows:
        xs, ys = _arrow_extrema(arrows, fonts, primary)
        if xs:
            extra_r = max(xs)
            extra_b = max(ys)
    content_right = max(max((b.right for b in boxes), default=margin), extra_r) + margin
    content_bottom = max(max((b.bottom for b in boxes), default=margin), extra_b) + margin
    header_right = margin + title_w + star_w + sub_w + (24 if diagram.badge else 0) + badge_w + margin
    width = int(math.ceil(max(content_right, header_right, margin * 2 + 80)))
    height = int(math.ceil(max(content_bottom, margin * 2 + m.title, 80)))
    labels: list[Label] = []
    star = None
    baseline = margin + m.title * 0.85
    if title:
        labels.append(Label(
            margin, baseline, title, m.title, "start", "bold", INK,
            rotate=-1.1, pivot=(margin, baseline - 3),
        ))
    cursor = margin + title_w
    if diagram.star and title:
        star = (cursor + 34, baseline - m.title * 0.55, m.title * 0.48)
        cursor += star_w
    if diagram.subtitle:
        labels.append(Label(cursor + 8, baseline, diagram.subtitle, m.text, "start", "normal", MUTED))
    badge = None
    if diagram.badge:
        bw = badge_w
        bh = m.name + 28
        bx = width - margin - bw
        by = max(8.0, margin * 0.25)
        badge = Box(
            id="_badge",
            kind="badge",
            x=bx,
            y=by,
            w=bw,
            h=bh,
            fill="#fff4f2",
            stroke=WARN,
            sw=3,
            rx=10,
            rotate=2.5,
            pivot=(bx + bw / 2, by + bh / 2),
        )
        _add(badge, bx + bw / 2, by + bh / 2 + m.name * 0.32, diagram.badge, m.name + 2, "middle", "bold", WARN)
        # rotate the badge label with the rectangle
        badge.labels[0].rotate = 2.5
        badge.labels[0].pivot = badge.pivot
    return star, labels, badge, width, height
