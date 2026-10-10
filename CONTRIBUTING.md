# Contributing

The picture is a function of the spec and the seed. Please leave it that way. The library, the CLI, and the MCP server should not call a model, and a new tool should not grow a hidden one.

## Setup

Python 3.10 or newer, and `libcairo` if you want PNG.

```bash
pip install -e '.[dev]'
pytest
```

`[dev]` installs pytest and the MCP extra, so the server tests run with the rest.

## A new diagram

Put the spec in `examples/` or `docs/` as YAML. Render the PNG at scale 2 and commit it next to the spec:

```bash
sketchgram docs/mine.yaml -o docs/mine.png --scale 2
```

The tests load every YAML file under `examples/` and `docs/`, check that it validates and renders, and check that a sibling PNG matches that render. If you change layout code, re-render the committed PNGs and look at them. The stage-1 figures in `examples/stage1_*.png` are regression pictures. Do not let them drift unless the change is the point.

## The spec

New fields belong on the pydantic models in `src/sketchgram/spec.py`. `src/sketchgram/diagram.schema.json` has to match `Diagram.model_json_schema()`. [`docs/spec.md`](docs/spec.md) lists every field and its default. If you add one, add the row.

## Fonts

Virgil and Mali are SIL OFL. Do not swap in a font whose licence is narrower. The licence files stay next to the font files.

## Authorship

Commits on this project are mine: GitHub user woletee, name Maryal, email `118590747+woletee@users.noreply.github.com`.
