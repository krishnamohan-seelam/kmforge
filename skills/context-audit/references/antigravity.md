# Antigravity

Documentation read 2026-11-29. The MCP page failed to load, so MCP details are limited.

## Context figure

- In the app, Settings > Projects > Customizations shows how many tokens customizations use
  [D2].
- Context views in the IDE and CLI were not checked [unknown].

## What loads

| Item | Behaviour | Tag |
| --- | --- | --- |
| Skill folders | `.agents/skills/` (legacy `.agent/skills/`) in the workspace, and `~/.gemini/config/skills/`; plugins add more | [D1] |
| CLI-only skill folders | `~/.gemini/antigravity-cli/skills/` and `~/.gemini/skills/` | [D3] |
| Skills | Names and descriptions are listed every turn; the body loads on activation; one folder level is scanned | [D1, D3] |
| `disable-model-invocation` | No manual-only or disable flag was found in the pages read | [unknown] |
| Duplicate names | An order of precedence applies by customization location; plugin skills are prefixed with the plugin name | [D3] |
| Linked skill folders | Symlinks and junctions are not covered | [unknown] |
| AGENTS.md, GEMINI.md | Always on, with no header needed: the workspace and `.agents/` copies, each parent up to the repository root, and the `~/.gemini/` and `~/.gemini/config/` copies. Subfolders below the workspace are not loaded | [D2] |
| Rule folders | `.agents/rules/` (legacy `.agent/rules/`) and `~/.gemini/config/rules/` | [D2] |
| `trigger: always_on` | Full text every turn | [D2] |
| `trigger: model_decision` | Path and description up front; the body is read on demand. Needs `description` | [D2] |
| `trigger: glob` | Applies to matching files; patterns go in `globs` or `glob` | [D2] |
| `trigger: manual` | Loaded by `@` mention; the CLI does not support rule mentions | [D2] |
| Missing or invalid trigger | The rule is silently discarded | [D2] |
| Size limits | 24,000 bytes per rule file, and a 20,000-token budget for global and always-on rules; over budget, the largest become pointers | [D2] |
| `@[label](path)` in a rule | Inlines the target file | [D2] |
| `skills.json`, `rules.json` | Can add, include or exclude entries | [D2, D3] |
| Hooks | `.agents/hooks.json`, `~/.gemini/config/hooks.json` and plugins. Their context cost is not established | [D4] |
| MCP servers | `mcp_config.json` in `.agents/` or `~/.gemini/config/`. Format and context cost are not established | [D3] |
| Workflows | Deprecated in favour of skills | [D5] |

## Reversible fixes

- Move a rule from `always_on` to `glob`, `model_decision` or `manual` [D2].
- Exclude a skill with `skills.json` [D3].
- For a skill that other tools also read, the manual-only flag may do nothing here, so
  shorten its description [unknown].

## Script coverage gaps

Not scanned [script], though the tool may load them:

- Skills, rules and instruction files in parent folders of the given repository root, and
  plugin folders [D1, D2].
- CLI-only skill folders, `_agents/` and `_agent/` [D3].
- The legacy IDE folder `~/.gemini/antigravity/skills/` [D1].
- Custom agents, which plugins can bundle [D6]; hooks [D4]; MCP servers [D3]; workflows
  [D5].

States and sizes to correct by hand:

- `skills.json` and `rules.json` are ignored [script], so listed items can be wrong in
  either direction [D3].
- `model_decision` counts the description but not the path [script]; both are loaded [D2].
- Inlined `@[label](path)` targets are not added to sizes, and the 20,000-token budget is
  not checked [script].

## Sources

- D1: https://antigravity.google/docs/skills?app=antigravity-ide
- D2: https://antigravity.google/docs/rules
- D3: https://antigravity.google/docs/customization-discovery/
- D4: https://antigravity.google/docs/hooks/
- D5: https://antigravity.google/docs/ide/workflows/
- D6: https://antigravity.google/docs/plugins/
