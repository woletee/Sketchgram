# Changelog

## 0.1.1 — 2026-12-17

- Long bar/card labels and subs wrap instead of clipping off the edge of the page, and the picture shifts so outside captions stay inside the margin.
- PNG is an optional extra now: `pip install sketchgram` draws SVG with no Cairo on the machine, `pip install 'sketchgram[png]'` adds PNG, and asking for PNG without it says so instead of raising an import error. The MCP extra carries the PNG extra, since the server returns PNG by default.
- Package metadata for PyPI (project URLs, classifiers, keywords), cross-platform CI, and a trusted-publishing workflow.
- A web playground under `playground/`, deployed to GitHub Pages by `.github/workflows/pages.yml`. It runs the real renderer in the browser via Pyodide; `scripts/build_playground.py` generates its bundle from `src/` and `examples/` so it cannot drift from the library.

- SVG numbers round the same way on Python 3.10, 3.11, and 3.12. A one-ulp difference in a sum no longer moves a label by a tenth of a pixel.
- A PNG mismatch reports the width, the height, and the byte length. The check still wants the same bytes.
- The MCP tools take a YAML string or an object. They do not open a path. `output_path` has to end in `.svg` or `.png` to match `format`.
- `validate_spec` returns `ok: false` when the spec cannot be drawn.
- An arrow cannot point at its own id. A note with no id cannot take over a block id.
- `title: no` stays the word no, and `seed: 010` is 10.

## 0.1.0

The first release. It is on `main`. It arrived as four pull requests.

- The library. A YAML spec, layout, and SVG or PNG. No model in the draw. PR #1, `core-library` into `main`.
- The CLI, and the gallery under `examples/`. PR #2, `cli-examples` into `core-library`.
- The stdio MCP server, optional extra `sketchgram[mcp]`. PR #3, `mcp-server` into `cli-examples`.
- The plugin, these docs, and CI on Python 3.10, 3.11, and 3.12. PR #4, `plugin-docs` into `mcp-server`.
