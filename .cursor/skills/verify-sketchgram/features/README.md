# sketchgram verification map

This directory is the maintained source for verifying sketchgram. Read this index, then use the matching feature file.

## Baseline preconditions

- The repo root is the current directory.
- `pip install -e '.[dev]'` has been run in this checkout.
- `python3 .cursor/skills/verify-sketchgram/scripts/verify.py --doctor` prints `doctor ok`.
- Specs are passed as YAML text. The MCP tools do not open a path.

## Driving conventions

- Run the helper from the repo root.
- Quote the spec text. Do not substitute a filename unless the feature says the CLI.
- A rendered SVG has to contain `<svg`. A rendered PNG has to start with the PNG magic bytes.
- Keep `artifacts/verify-sketchgram/report.txt` after the run.

## Proof and skip reporting

- Record the command, the exit code, and the report line that matches the feature.
- A tool error is not success, even when the process exits 0.
- Report a skipped `claude plugin validate` as skipped, with the reason. Do not call the shape check a substitute for that command.

## Features

- [Draw a spec](./draw-spec.md) covers the CLI and the library render of a committed spec.
- [MCP over stdio](./mcp-stdio.md) covers listing tools, validating, and rendering through the server.
