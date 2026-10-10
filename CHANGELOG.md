# Changelog

Nothing is tagged yet. `0.1.0` is the first cut, landed as four stacked pull requests. Merge them in order so each one sits on the branch under it. #1 is already on `main`.

## 0.1.0

- The library. A YAML spec, layout, and SVG or PNG. No model in the draw. PR #1, `core-library` into `main`.
- The CLI, and the gallery under `examples/`. PR #2, `cli-examples` into `core-library`.
- The stdio MCP server, optional extra `sketchgram[mcp]`. PR #3, `mcp-server` into `cli-examples`.
- The plugin, these docs, and CI on Python 3.10, 3.11, and 3.12. PR #4, `plugin-docs` into `mcp-server`.
