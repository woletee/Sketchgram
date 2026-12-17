# sketchgram playground

The public playground: edit a YAML spec, watch the real sketchgram
renderer draw it, download SVG/PNG, share the spec as a link. It runs
entirely in the browser — Python via [Pyodide](https://pyodide.org),
the same `sketchgram` package code as the library, no server.

Live at <https://woletee.github.io/Sketchgram/> once GitHub Pages is
enabled for the repository (Settings → Pages → Source: GitHub Actions)
and the `pages` workflow has run on `main`.

## Files

- `index.html`, `style.css`, `app.js` — the page. No build framework.
- `bundle.js` — **generated, gitignored.** The package source, fonts,
  example specs, and a pre-rendered default diagram, packed by
  `scripts/build_playground.py` from `src/` and `examples/` so the
  playground cannot drift from the library. The Pages workflow runs
  the script and deploys the result; never edit `bundle.js` by hand.

## Local preview

```bash
pip install pydantic PyYAML fonttools brotli   # or: pip install .
python scripts/build_playground.py
python -m http.server --directory playground 8000
# open http://localhost:8000/
```

Re-run the build script after changing anything in `src/` or
`examples/`; the page itself needs no rebuild.

## How boot works (and fails)

A pre-rendered VAE diagram is on screen immediately. Pyodide then loads
from a CDN — jsDelivr's full distribution first, then unpkg, then
cdnjs — each attempt time-boxed, with visible stages. If every CDN
fails, the page says so and offers a retry (which rotates the starting
CDN) instead of spinning forever. `?cdn=unpkg` (or `jsdelivr` /
`cdnjs`) forces a single source, for debugging.
