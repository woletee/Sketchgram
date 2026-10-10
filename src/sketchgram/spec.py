"""Validated diagram spec. A dict, a YAML string, or a path to either."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal, Mapping, Union

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from sketchgram.palettes import COLORS, PALETTE_NAMES

ColorName = Literal["teal", "orange", "purple", "pink", "gray"]
_ID = r"^[A-Za-z_][A-Za-z0-9_-]*$"
_HEX = r"^#[0-9A-Fa-f]{6}$"


class SpecError(ValueError):
    """The spec is not a diagram sketchgram can draw."""


class SpecModel(BaseModel):
    # loc_by_alias so a bad `from:` is reported as `from`, which is what the YAML says.
    model_config = ConfigDict(extra="forbid", populate_by_name=True, loc_by_alias=True)


class Style(SpecModel):
    palette: Literal["pastel"] = "pastel"
    font: Literal["virgil", "mali"] = "virgil"
    text_size: Literal["small", "medium", "large"] = "medium"
    seed: int = 1
    background: str = Field(default="#ffffff", pattern=_HEX)


class TextLine(SpecModel):
    text: str
    weight: Literal["normal", "bold"] = "normal"
    size: Literal["small", "text", "name"] | None = None
    fill: str | None = None


Line = Union[str, TextLine]


class Block(SpecModel):
    id: str = Field(pattern=_ID)
    label: str = ""
    sub: str | None = None
    lines: list[Line] = Field(default_factory=list)
    shrink: float = Field(default=1.0, gt=0, le=4)
    kind: Literal["bar", "card", "panel", "input", "latent", "output", "circle"] = "bar"
    hatch: bool | None = None
    dashed: bool | None = None
    width: float | None = Field(default=None, gt=0, le=8)


class Group(SpecModel):
    id: str = Field(pattern=_ID)
    label: str = ""
    sub: str | None = None
    color: ColorName = "gray"
    blocks: list[Block] = Field(default_factory=list)
    dashed: bool = False
    frame: bool = True
    caption: str | None = None
    # "title" draws `sub` as a second section heading; "muted" keeps it as a quiet line.
    sub_style: Literal["muted", "title"] = "muted"
    flow: Literal["row", "column"] = "row"
    row: int | None = Field(default=None, ge=0, le=64)
    col: int | None = Field(default=None, ge=0, le=64)
    colspan: int = Field(default=1, ge=1, le=32)
    rowspan: int = Field(default=1, ge=1, le=32)
    halign: Literal["start", "center", "end"] = "start"
    valign: Literal["start", "center", "end"] | None = None
    fill_cell: bool = False
    gap: float | None = Field(default=None, gt=0, le=200)


class Arrow(SpecModel):
    src: str = Field(alias="from")
    to: str
    label: str | None = None
    dashed: bool = False
    color: str | None = None
    route: Literal["auto", "straight", "orthogonal", "curve"] = "auto"
    head: bool = True
    sw: float | None = Field(default=None, gt=0, le=8)


class KeyItem(SpecModel):
    label: str
    color: ColorName = "gray"
    dashed: bool = False


class NoteItem(SpecModel):
    label: str
    text: str | None = None


class Note(SpecModel):
    id: str | None = Field(default=None, pattern=_ID)
    kind: Literal["loss", "note", "legend", "callout"] = "note"
    label: str | None = None
    text: str | None = None
    lines: list[Line] = Field(default_factory=list)
    items: list[NoteItem] = Field(default_factory=list)
    footer: str | None = None
    footer_color: str | None = None
    key: list[KeyItem] = Field(default_factory=list)
    color: ColorName | None = None
    attach: str | None = None
    place: Literal["above", "below", "left", "right"] = "above"
    shape: Literal["auto", "card", "pill", "text", "circle", "output"] = "auto"
    dashed: bool = False
    row: int | None = Field(default=None, ge=0, le=64)
    col: int | None = Field(default=None, ge=0, le=64)
    colspan: int = Field(default=1, ge=1, le=32)
    rowspan: int = Field(default=1, ge=1, le=32)
    halign: Literal["start", "center", "end"] = "start"
    valign: Literal["start", "center", "end"] | None = None
    fill_cell: bool = False
    tone: Literal["normal", "warn"] = "normal"


class Diagram(SpecModel):
    title: str | None = None
    subtitle: str | None = None
    badge: str | None = None
    star: bool = False
    style: Style = Field(default_factory=Style)
    groups: list[Group] = Field(default_factory=list)
    arrows: list[Arrow] = Field(default_factory=list)
    notes: list[Note] = Field(default_factory=list)

    @model_validator(mode="after")
    def _cross_check(self) -> Diagram:
        seen: dict[str, str] = {}

        def claim(ident: str, where: str) -> None:
            if ident in seen:
                raise ValueError(f"{where}: duplicate id {ident!r} (already used at {seen[ident]})")
            seen[ident] = where

        for gi, group in enumerate(self.groups):
            claim(group.id, f"groups.{gi}.id")
            for bi, block in enumerate(group.blocks):
                claim(block.id, f"groups.{gi}.blocks.{bi}.id")
        for ni, note in enumerate(self.notes):
            if note.id:
                claim(note.id, f"notes.{ni}.id")
        for ai, arrow in enumerate(self.arrows):
            _check_color(arrow.color, f"arrows.{ai}.color")
            if arrow.src == arrow.to:
                raise ValueError(f"arrows.{ai}.from: arrow {arrow.src!r} cannot point at itself")
            if arrow.src not in seen:
                raise ValueError(f"arrows.{ai}.from: arrow starts at unknown id {arrow.src!r}")
            if arrow.to not in seen:
                raise ValueError(f"arrows.{ai}.to: arrow ends at unknown id {arrow.to!r}")
        for ni, note in enumerate(self.notes):
            _check_color(note.footer_color, f"notes.{ni}.footer_color", allow_warn=True)
            if note.attach and note.attach not in seen:
                raise ValueError(f"notes.{ni}.attach: note attaches to unknown id {note.attach!r}")
            if note.attach and note.attach == note.id:
                raise ValueError(f"notes.{ni}.attach: note {note.id!r} cannot attach to itself")
            if note.attach and (note.row is not None or note.col is not None):
                raise ValueError(
                    f"notes.{ni}: note {note.id or note.label!r} has both attach and a grid cell"
                )
            for li, line in enumerate(note.lines):
                if isinstance(line, TextLine):
                    _check_color(line.fill, f"notes.{ni}.lines.{li}.fill", allow_tokens=True)
        for gi, group in enumerate(self.groups):
            for bi, block in enumerate(group.blocks):
                for li, line in enumerate(block.lines):
                    if isinstance(line, TextLine):
                        _check_color(line.fill, f"groups.{gi}.blocks.{bi}.lines.{li}.fill", allow_tokens=True)
        return self


def _check_color(
    value: str | None,
    what: str,
    allow_warn: bool = False,
    allow_tokens: bool = False,
) -> None:
    if value is None:
        return
    tokens = {"dark", "muted", "warn", "ink"}
    if allow_warn and value == "warn":
        return
    if allow_tokens and value in tokens:
        return
    if value in COLORS or (value.startswith("#") and len(value) == 7):
        try:
            int(value[1:], 16)
            return
        except ValueError:
            pass
    if value in COLORS:
        return
    known = ", ".join(COLORS)
    raise ValueError(f"unknown {what} {value!r} (palette colour, {known}, or #hex)")


def json_schema() -> dict[str, Any]:
    """JSON Schema for a diagram spec (draft 2020-12, as emitted by pydantic)."""
    schema = Diagram.model_json_schema()
    schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
    return schema


def schema_path() -> Path:
    return Path(__file__).resolve().parent / "diagram.schema.json"


def load_spec(
    spec: Diagram | Mapping[str, Any] | str | Path,
    *,
    allow_paths: bool = True,
) -> Diagram:
    """Accept a Diagram, a dict, a YAML/JSON string, or a path to a spec file.

    `allow_paths` is for the CLI. The MCP tools pass False so a one-line
    string is always a document, never a file on the machine.
    """
    if isinstance(spec, Diagram):
        return spec
    try:
        data = _coerce(spec, allow_paths=allow_paths)
        if data is None:
            data = {}
        if not isinstance(data, Mapping):
            raise SpecError("spec must be a mapping of diagram fields")
        return Diagram.model_validate(data)
    except ValidationError as exc:
        raise SpecError(str(exc)) from exc
    except SpecError:
        raise
    except ValueError as exc:
        raise SpecError(str(exc)) from exc


def _coerce(spec: Mapping[str, Any] | str | Path, *, allow_paths: bool) -> Any:
    if isinstance(spec, Mapping):
        return spec
    if isinstance(spec, Path):
        if not allow_paths:
            raise SpecError("spec must be a mapping or a YAML string")
        return _load_path(spec)
    if isinstance(spec, str):
        # A multiline string is a document. Only short, single-line values are paths.
        if allow_paths and "\n" not in spec and len(spec) < 4096:
            path = Path(spec)
            if path.is_file():
                return _load_path(path)
            if spec.endswith((".yaml", ".yml", ".json")):
                raise SpecError(f"spec file not found: {spec}")
        try:
            return yaml.load(spec, Loader=_SpecLoader)
        except yaml.YAMLError as exc:
            raise SpecError(f"could not parse spec as YAML: {exc}") from exc
    raise SpecError(f"spec must be a dict, YAML string, or path, not {type(spec).__name__}")


def _load_path(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise SpecError(f"could not parse {path} as JSON: {exc}") from exc
    try:
        return yaml.load(text, Loader=_SpecLoader)
    except yaml.YAMLError as exc:
        raise SpecError(f"could not parse {path} as YAML: {exc}") from exc


# YAML 1.1 would turn "no" into false, "010" into octal 8, and "1:30" into 90.
_DROP_TAGS = {
    "tag:yaml.org,2002:bool",
    "tag:yaml.org,2002:timestamp",
    "tag:yaml.org,2002:int",
    "tag:yaml.org,2002:float",
}
_DECIMAL_INT = re.compile(r"^[-+]?(?:0|[1-9][0-9]*)$")
_DECIMAL_FLOAT = re.compile(
    r"^(?:"
    r"[-+]?(?:[0-9][0-9]*)\.[0-9]*(?:[eE][-+][0-9]+)?"
    r"|[-+]?(?:[0-9][0-9]*)(?:[eE][-+][0-9]+)"
    r"|\.[0-9]+(?:[eE][-+][0-9]+)?"
    r"|[-+]?\.(?:inf|Inf|INF)"
    r"|\.(?:nan|NaN|NAN)"
    r")$"
)


class _SpecLoader(yaml.SafeLoader):
    pass


_SpecLoader.yaml_implicit_resolvers = {
    key: [(tag, pattern) for tag, pattern in rows if tag not in _DROP_TAGS]
    for key, rows in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_SpecLoader.add_implicit_resolver("tag:yaml.org,2002:int", _DECIMAL_INT, list("-+0123456789"))
_SpecLoader.add_implicit_resolver("tag:yaml.org,2002:float", _DECIMAL_FLOAT, list("-+0123456789."))


# Re-exported so callers can see the legal palette names next to the schema.
__all__ = [
    "Arrow",
    "Block",
    "Diagram",
    "Group",
    "Note",
    "SpecError",
    "Style",
    "json_schema",
    "load_spec",
    "schema_path",
    "PALETTE_NAMES",
]
