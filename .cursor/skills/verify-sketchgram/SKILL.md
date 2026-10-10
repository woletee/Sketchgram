---
name: verify-sketchgram
description: >
  Drive sketchgram from the checkout. Render every committed YAML spec and
  talk to the MCP server over stdio. Use when a change touches drawing, the
  CLI, the MCP tools, or the plugin bundle.
---

# Verify sketchgram

sketchgram is a library, a CLI, and a stdio MCP server. There is no web UI. Two runs can go at once. Each one starts its own `python -m sketchgram.mcp_server` process. They do not share a port. PNG font files go in the user's cache, under `~/.cache/sketchgram/`.

## Launch

From the repo root, with the dev extra installed (`pip install -e '.[dev]'`):

```bash
python3 .cursor/skills/verify-sketchgram/scripts/verify.py
```

The process is done when it prints `wrote artifacts/verify-sketchgram/report.txt` and exits 0. There is no server left running. The stdio client closes the MCP process when the call returns.

## Doctor

```bash
python3 .cursor/skills/verify-sketchgram/scripts/verify.py --doctor
```

This checks that `sketchgram`, `cairosvg`, and `mcp` import, and that `fc-cache` is on `PATH`. It prints `doctor ok` or the missing piece. It does not draw.

## Drive

The script is the harness. It does three things, in order:

1. Render every `*.yaml` file in `examples/` and `docs/` to SVG and to a PNG at scale 1.
2. Start `python -m sketchgram.mcp_server` over stdio, list the tools, validate `examples/vae.yaml` as text, and render that spec as SVG.
3. Check the Cursor plugin files and record whether `claude` is on `PATH`.

Pass the spec as the file's text. Do not pass the path. The MCP tools do not open files.

## Evidence

The script writes `artifacts/verify-sketchgram/report.txt`. One line per spec gives the SVG length and the PNG length. The MCP lines name the tools and the SVG length for `examples/vae.yaml`. The file is the proof. Do not delete it during cleanup.

## Cleanup

The script does not leave a process. Do not kill `python` by name. If you start an MCP server yourself to follow a feature file, stop that process by its pid. Cleanup does not remove `artifacts/verify-sketchgram/`.

## Helpers

`scripts/verify.py` is the only helper. Run it as shown in Launch. `--doctor` is the read-only check.
