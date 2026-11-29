# kmforge

My skills, agents, hooks and prompts for AI coding tools.

## Contents

| Item | Type | What it does | Status |
| --- | --- | --- | --- |
| [context-audit](docs/context-audit.md) | Skill | Finds what bloats an agent's context | Skill, measuring script and installer written; not yet run in any tool. Claude Code, Copilot and Antigravity: written from their docs |

## Install

Previews by default; `--apply` makes the changes. See [install](docs/install.md) for tool
support, updates and removal.

```bash
python install/install.py --tool claude
```

## context-audit: measure

Needs Python 3.11 or later. The script only reads files.

```bash
python skills/context-audit/scripts/measure.py --tool claude --repo path/to/repo
```

`--tool` is `claude`, `copilot` or `antigravity`. `--home` overrides the profile folder.

The JSON report lists skills, agents, instruction files, hooks and MCP servers (coverage
varies by tool), with duplicate skill names, warnings and what was not measured. It leaves
out file bodies, descriptions and setting values, but it does list names and paths, so
check it before sharing.

| State | Meaning |
| --- | --- |
| `always` | In context on every turn |
| `conditional` | Loaded when a matching file is in play |
| `on_demand` | Loaded only when asked for or judged relevant |
| `not_loaded` | On disk, but the tool does not load it |
| `unknown` | Load behaviour is not established |

Reading the numbers:

- Token figures are estimates at 4 characters per token. Use the tool's own context view
  for exact figures.
- `on_demand` shows 0 characters, although some tools still list an item's description.
- `unknown` items carry a size where there is one. It is not part of the `always` total.
- States follow the [listed docs](docs/context-audit.md#sources-read-2026-11-29) and have
  not all been observed in each tool.

## Test

Needs pytest.

```bash
python -m pytest -q
```
