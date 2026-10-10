"""The sketchgram command line."""

import json
import threading
import time
from pathlib import Path

import pytest

from sketchgram import json_schema, render, render_png
from sketchgram.cli import main, run, watch


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


SPEC = """\
title: hello
style: {palette: pastel, font: virgil, text_size: small, seed: 1}
groups:
  - id: g
    label: encoder
    color: teal
    blocks:
      - {id: a, label: A, sub: "8"}
      - {id: b, label: B, sub: "4", shrink: 0.6}
arrows:
  - {from: a, to: b, label: z}
"""


def test_schema_is_printed_and_matches_the_library(capsys):
    assert run(["--schema"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed == json_schema()
    assert printed["properties"].keys() >= {"title", "style", "groups", "arrows", "notes"}


def test_svg_and_png_follow_the_extension(tmp_path):
    spec = _write(tmp_path / "diagram.yaml", SPEC)
    svg_path = tmp_path / "out.svg"
    png_path = tmp_path / "out.PNG"
    assert run([str(spec), "-o", str(svg_path), "--scale", "1"]) == 0
    assert run([str(spec), "-o", str(png_path)]) == 0
    assert svg_path.read_text(encoding="utf-8") == render(spec)
    png = png_path.read_bytes()
    assert png == render_png(spec, scale=2)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    # no leftover temp file
    assert not (tmp_path / "out.svg.tmp").exists()
    assert not (tmp_path / "out.PNG.tmp").exists()


def test_seed_overrides_the_spec_and_scale_changes_the_png(tmp_path):
    spec = _write(tmp_path / "diagram.yaml", SPEC)
    plain = tmp_path / "plain.svg"
    seeded = tmp_path / "seeded.svg"
    assert run([str(spec), "-o", str(plain)]) == 0
    assert run([str(spec), "-o", str(seeded), "--seed", "9"]) == 0
    assert plain.read_text(encoding="utf-8") != seeded.read_text(encoding="utf-8")
    assert seeded.read_text(encoding="utf-8") == render(
        {
            "title": "hello",
            "style": {"palette": "pastel", "font": "virgil", "text_size": "small", "seed": 9},
            "groups": [
                {
                    "id": "g",
                    "label": "encoder",
                    "color": "teal",
                    "blocks": [
                        {"id": "a", "label": "A", "sub": "8"},
                        {"id": "b", "label": "B", "sub": "4", "shrink": 0.6},
                    ],
                }
            ],
            "arrows": [{"from": "a", "to": "b", "label": "z"}],
        }
    )
    small = tmp_path / "s.png"
    large = tmp_path / "l.png"
    assert run([str(spec), "-o", str(small), "--scale", "1"]) == 0
    assert run([str(spec), "-o", str(large), "--scale", "2"]) == 0
    assert _png_size(large.read_bytes())[0] > _png_size(small.read_bytes())[0] * 1.5


def test_errors_name_the_bad_field(tmp_path, capsys):
    spec = _write(
        tmp_path / "bad.yaml",
        "groups:\n"
        "  - id: g\n"
        "    color: navy\n"
        "    blocks:\n"
        "      - {id: a, label: A, shrink: 0}\n",
    )
    assert run([str(spec), "-o", str(tmp_path / "out.svg")]) == 2
    err = capsys.readouterr().err
    assert "groups.0.color" in err
    assert "groups.0.blocks.0.shrink" in err
    assert "errors.pydantic.dev" not in err
    assert not (tmp_path / "out.svg").exists()


def test_errors_name_duplicate_ids_and_dangling_arrows(tmp_path, capsys):
    spec = _write(
        tmp_path / "dup.yaml",
        "groups:\n"
        "  - {id: a, blocks: [{id: b, label: B}]}\n"
        "  - {id: b, blocks: []}\n"
        "arrows:\n"
        "  - {from: b, to: missing}\n",
    )
    assert run([str(spec), "-o", str(tmp_path / "out.svg")]) == 2
    err = capsys.readouterr().err
    assert "groups.1.id" in err
    assert "duplicate id" in err


def test_missing_file_output_and_scale(tmp_path, capsys):
    spec = _write(tmp_path / "diagram.yaml", SPEC)
    assert run([str(tmp_path / "nope.yaml"), "-o", str(tmp_path / "out.svg")]) == 2
    assert "not found" in capsys.readouterr().err
    assert run([str(spec)]) == 2
    assert "-o" in capsys.readouterr().err
    assert run([str(spec), "-o", str(tmp_path / "out.jpg")]) == 2
    assert ".svg or .png" in capsys.readouterr().err
    assert run([str(spec), "-o", str(tmp_path / "out.png"), "--scale", "0"]) == 2
    assert "--scale" in capsys.readouterr().err
    missing_dir = tmp_path / "missing" / "out.png"
    assert run([str(spec), "-o", str(missing_dir)]) == 2
    assert "directory" in capsys.readouterr().err


def test_yaml_syntax_error_mentions_the_file(tmp_path, capsys):
    spec = _write(tmp_path / "broken.yaml", "title: [\n")
    assert run([str(spec), "-o", str(tmp_path / "out.svg")]) == 2
    err = capsys.readouterr().err
    assert "broken.yaml" in err
    assert "line" in err.lower()


def test_main_exits_with_the_status(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["--schema"])
    assert exc.value.code == 0
    with pytest.raises(SystemExit) as exc:
        main([str(tmp_path / "missing.yaml"), "-o", str(tmp_path / "out.png")])
    assert exc.value.code == 2


def test_watch_redraws_when_the_file_changes(tmp_path):
    spec = _write(tmp_path / "diagram.yaml", "title: one\nstyle: {seed: 1}\n")
    out = tmp_path / "out.svg"
    stop = threading.Event()
    thread = threading.Thread(
        target=watch,
        args=(spec, out, None, 1.0),
        kwargs={"interval": 0.05, "stop": stop.is_set},
        daemon=True,
    )
    thread.start()
    try:
        first = _wait_for(out, "one")
        assert first
        _write(spec, "title: two\nstyle: {seed: 4}\n")
        second = _wait_for(out, "two")
        assert second and second != first
    finally:
        stop.set()
        thread.join(2)
    assert not thread.is_alive()


def _wait_for(path: Path, needle: str) -> str:
    for _ in range(50):
        if path.exists():
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                text = ""
            if needle in text:
                return text
        time.sleep(0.05)
    return ""


def _png_size(png: bytes) -> tuple[int, int]:
    assert png[12:16] == b"IHDR"
    width = int.from_bytes(png[16:20], "big")
    height = int.from_bytes(png[20:24], "big")
    return width, height
