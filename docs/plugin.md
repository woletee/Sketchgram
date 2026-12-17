# The plugin

`plugin/` is the bundle I give to a client that can hold a skill and an MCP server. The skill teaches the client how to turn a module, or a paragraph, into a spec. The server draws the spec. The client is not supposed to invent the pixels.

The skill is `plugin/SKILL.md`. The frontmatter `name` is `sketchgram` and the `description` says when to load it. Three worked examples are in the skill, code or prose in and YAML out. The same YAML is committed here, and the pictures below are renders of those files.

![A small encoder, from a PyTorch module](from-pytorch.png)

[`from-pytorch.yaml`](from-pytorch.yaml)

![A residual block, from a Flax module](from-jax.png)

[`from-jax.yaml`](from-jax.yaml)

![A classifier, from one sentence](from-prose.png)

[`from-prose.yaml`](from-prose.yaml)

## What is in the bundle

```
plugin/
  SKILL.md                         the skill
  bin/sketchgram-mcp               launcher
  .claude-plugin/plugin.json       Claude Code manifest, mcpServers inline
  .cursor/mcp.json                 Cursor project MCP config
  .cursor/rules/sketchgram.mdc     Cursor project rule
  .cursor-plugin/plugin.json       Cursor plugin manifest
  mcp.json                         MCP config for that Cursor plugin
```

The launcher tries `import sketchgram` first. It only falls back to the checkout when the missing module is `sketchgram`. Any other import error is raised as itself. If the fallback runs, it puts the checkout's `src/` on the path. The parent of `plugin/` has to be the repo for that path to work. Either way, install the extra first:

```bash
pip install 'sketchgram[mcp]'
```

(From a checkout, `pip install -e '.[mcp]'` is the same thing.)

## Claude Code

The manifest format I followed is the one in [Claude Code's plugin manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference). `name` is the required field. `mcpServers` as an inline map is one of the shapes that page lists, and `${CLAUDE_PLUGIN_ROOT}` is the plugin directory. Skills live at the plugin root, not inside `.claude-plugin/`. A plugin with a single `SKILL.md` and no `skills/` directory is loaded as one skill, which is the layout in [Create plugins](https://code.claude.com/docs/en/plugins).

From the repo root:

```bash
claude --plugin-dir plugin
```

`claude plugin validate plugin` passed with Claude Code 2.1.296, installed from npm for that check. I did not install the plugin from a marketplace, and I did not start a Claude Code session with it.

The server entry is `python3` with `${CLAUDE_PLUGIN_ROOT}/bin/sketchgram-mcp`. That works when the plugin stays inside this checkout. A copy of `plugin/` on its own will only work if `sketchgram` is already importable in that `python3`.

## Cursor

Two different layouts are documented, and the bundle has both. I checked that `.cursor-plugin/plugin.json` names a `mcpServers` file that exists, that `SKILL.md` is at the plugin root, and that the `rules` path is a directory. I have not installed the plugin through the Cursor marketplace, and I have not reloaded it in the Cursor app.

Project config, from [the MCP docs](https://cursor.com/docs/mcp) and [the rules docs](https://cursor.com/docs/rules): `.cursor/mcp.json` holds `mcpServers`, and a project rule is an `.mdc` file under `.cursor/rules` with `description` in the frontmatter. Those files are in `plugin/.cursor/`. Cursor looks for them at the project root, not under `plugin/`. Copy them up if you want this repo to use them:

```bash
mkdir -p .cursor/rules
cp plugin/.cursor/mcp.json .cursor/mcp.json
cp plugin/.cursor/rules/sketchgram.mdc .cursor/rules/sketchgram.mdc
```

The copied `mcp.json` uses `${workspaceFolder}`, which is the sketchgram checkout, and starts `plugin/bin/sketchgram-mcp`.

A Cursor plugin, from [the plugin reference](https://cursor.com/docs/plugins), is a different shape: `.cursor-plugin/plugin.json`, a root `mcp.json`, and a root `SKILL.md` when there is no `skills/` directory. Rules are discovered from `rules/` unless the manifest points somewhere else. I pointed `rules` at `./.cursor/rules` and `mcpServers` at `./mcp.json`, so the project files and the plugin files are not two copies of the rule. The root `mcp.json` uses `${CURSOR_PLUGIN_ROOT}`, which those docs name as the plugin directory. `${workspaceFolder}` would be the wrong variable there.

I am less sure about a marketplace install than about the file layout. The docs say a local plugin can be copied to `~/.cursor/plugins/local/<name>` and reloaded. If that copy is only the `plugin/` directory, the launcher will not find `src/` next to it. Install `sketchgram[mcp]` into the `python3` on that machine's PATH first, and the import succeeds without the checkout.
