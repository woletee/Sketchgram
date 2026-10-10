# Draw a spec

A user with a YAML file gets an SVG or a PNG from the `sketchgram` command. The same file also renders through the library.

## Sub-features

- `draw-svg` writes an SVG for a committed example.
- `draw-png` writes a PNG for the same example.
- `draw-all` renders every YAML file under `examples/` and `docs/`.

## How to get to it (user POV)

- Run `sketchgram examples/vae.yaml -o out.svg` from the repo root.
- Run `sketchgram examples/vae.yaml -o out.png` from the repo root.
- Run `python3 .cursor/skills/verify-sketchgram/scripts/verify.py` to draw every committed spec.

## Driving it with verify.py

Preconditions:

- `python3 .cursor/skills/verify-sketchgram/scripts/verify.py --doctor` prints `doctor ok`.
- `examples/vae.yaml` exists.

- **Draw every spec.** Run `python3 .cursor/skills/verify-sketchgram/scripts/verify.py`. Exit code 0. `artifacts/verify-sketchgram/report.txt` has one `render` line per YAML file, and each line has `svg=` and `png=`.
- **CLI SVG.** Run `sketchgram examples/vae.yaml -o /tmp/sketchgram-vae.svg`. Exit code 0. The file starts with `<svg` or an XML declaration followed by `<svg`.
- **CLI PNG.** Run `sketchgram examples/vae.yaml -o /tmp/sketchgram-vae.png`. Exit code 0. The file starts with the PNG magic bytes.

## Gotchas

- `--scale` applies to PNG only. SVG ignores it.
- A missing `-o` exits 2 and writes nothing.
- The report lengths are not a pixel lock. The committed PNG tests are that lock.
