# Changelog

## Unreleased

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
