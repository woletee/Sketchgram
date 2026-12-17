# Releasing sketchgram

The order matters: merge first, then enable GitHub Pages so the
playground is live, then PyPI (the README and the MCP configs assume
`pip install sketchgram` works), then the GitHub release, then the
announcements. The playground and the PyPI publish are independent —
either can land first — but do not announce until both work.
Publishing uses trusted publishing, so no API token is stored in
GitHub or anywhere else.

## 1. One-time PyPI setup (account owner only)

1. Create/sign in to a PyPI account and enable two-factor authentication.
2. Go to PyPI → Your projects → Publishing → Add a pending publisher
   (the project does not exist yet, so it starts as "pending"), with:
   - PyPI project name: `sketchgram`
   - Owner: `woletee`
   - Repository name: `Sketchgram`
   - Workflow name: `publish.yml`
   - Environment name: `pypi`
3. In GitHub → Settings → Environments, create an environment named
   `pypi` (no secrets needed; optionally require your approval to deploy).

Repeat the same on TestPyPI (test.pypi.org) if you want the dry run in
step 4 — TestPyPI is a separate account and a separate pending publisher.

## 2. Merge and check CI

1. Push `release/v0.1.1`, open a PR, and let CI go green on Ubuntu,
   macOS, and Windows × Python 3.10–3.12. The Windows/macOS Cairo
   install steps have not run before; if one fails, fix the workflow,
   not the tests.
2. Merge to `main`.

## 3. Enable GitHub Pages (the playground)

One-time, repository owner only: GitHub → Settings → Pages →
**Source: GitHub Actions**. Then run the `pages` workflow once
(Actions → pages → Run workflow), or push any change under
`playground/`, `src/`, or `examples/` to `main`. The workflow
generates `playground/bundle.js` from `src/` and `examples/` and
deploys `playground/` to <https://woletee.github.io/Sketchgram/>.

Open that URL and check: the VAE diagram is visible immediately, the
live renderer takes over within a few seconds, editing the YAML
redraws, and SVG/PNG download works. This step is independent of the
PyPI publish below — but the playground's `pip install sketchgram`
chip only becomes true after step 5, so finish both before announcing.

## 4. TestPyPI dry run (recommended, once)

```bash
python -m build
python -m twine upload --repository testpypi dist/*
pip install --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ 'sketchgram[mcp]'
sketchgram examples/vae.yaml -o /tmp/vae.png
uvx --from 'sketchgram[mcp]' sketchgram-mcp   # Ctrl-C after it starts
```

Check the TestPyPI project page renders the README and the badges resolve.

## 5. Tag and GitHub release (this publishes to PyPI)

```bash
git checkout main && git pull
git tag v0.1.1
git push origin v0.1.1
```

Then create a GitHub release from tag `v0.1.1`. Publishing the release
triggers `.github/workflows/publish.yml`, which builds the sdist and
wheel and uploads them to PyPI via OIDC. Watch the Actions run; when it
is green, verify from a clean environment:

```bash
pip install sketchgram
pip install 'sketchgram[png]'
sketchgram examples/transformer.yaml -o /tmp/transformer.png
```

Release notes draft:

> **sketchgram 0.1.1** — hand-drawn ML architecture diagrams from a short
> YAML spec. Library, CLI, MCP server, and a Claude Code/Cursor plugin;
> no model is called, a spec and a seed decide the picture.
>
> - First PyPI release: `pip install sketchgram` (SVG),
>   `pip install 'sketchgram[png]'` (PNG), `pip install 'sketchgram[mcp]'`
>   (MCP server for Claude Desktop / Cursor).
> - Long labels and subs wrap instead of clipping off the page.
> - PNG/Cairo is optional; SVG-only installs stay small.
> - Hardening from the unreleased pile: deterministic SVG numbers across
>   Python versions, MCP tools take a spec not a path, stricter ids.

## 6. Repository presentation (GitHub settings, once)

- Description: "Hand-drawn ML architecture diagrams from a short YAML
  spec — library, CLI, and MCP server. No model in the loop."
- Topics: `diagrams-as-code`, `mcp`, `machine-learning`, `pytorch`,
  `svg`, `architecture-diagrams`, `claude-code`, `cursor`, `python`.
- Website: the playground, https://woletee.github.io/Sketchgram/
- Social preview image: `examples/transformer.png` or
  `docs/overview.png` (1280×640 crop).

## 7. MCP registry and marketplaces

1. Official MCP Registry (registry.modelcontextprotocol.io): publish a
   `server.json` naming `io.github.woletee/sketchgram`, package
   `sketchgram` from PyPI, transport stdio, run via
   `uvx --from 'sketchgram[mcp]' sketchgram-mcp`. Verify the current
   `server.json` schema and the `mcp-publisher` CLI flow in the registry
   docs at submission time; it changes.
2. Claude Code plugin marketplace: test `claude --plugin-dir plugin`
   end to end first (ask it to draw a model), then submit the plugin
   through the marketplace flow in the Claude Code docs.
3. Cursor marketplace: install the plugin locally from a copy of
   `plugin/` (not the checkout) and reload, per `docs/plugin.md` — that
   path is untested. Fix what breaks, then submit.

Do not announce marketplace availability until each install path has
actually been run once.

## 8. Launch post draft

> I kept redrawing the same ML architecture diagrams by hand, so I made
> sketchgram: a short YAML spec in, a hand-drawn diagram out. Bars shrink
> for downsamples, losses get pink notes, tensor shapes sit under the
> blocks. No model is called — a spec and a seed decide the picture, so
> the figure lives in git next to the code.
>
> Library, CLI, and an MCP server, so Claude/Cursor can draw your model
> from its code:
>
> `pip install sketchgram` · `uvx --from 'sketchgram[mcp]' sketchgram-mcp`
>
> Try it without installing: woletee.github.io/Sketchgram
> github.com/woletee/Sketchgram

Attach `examples/transformer.png` and a 20-second clip of the MCP server
drawing a model from a paragraph. Post where ML researchers already are
(X, Hacker News "Show HN", r/MachineLearning) after the PyPI install is
verified from a clean machine.
