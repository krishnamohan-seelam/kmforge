# GitHub Copilot in VS Code

Documentation read 2026-11-29. It covers VS Code only.

## Session type

- Settle this first: what loads depends on the harness (Copilot, Local, Claude or Codex)
  [D1]. This file and `--tool copilot` target Copilot and Local [script]. The docs say Local
  is deprecated, with removal in February 2027 [D3].

## Context figure

- Agent Debug Logs (preview) show token use, and "Discovery" events show whether a
  customization was loaded, skipped or rejected. Enable logging first: it does not capture
  earlier events [D5].
- "Chat: Open Customizations" lists loaded files and their source [D4].
- A context window meter in chat is not covered by the pages read [unknown].

## What loads

| Item | Behaviour | Tag |
| --- | --- | --- |
| Skill folders, Copilot | `.github/skills/` and `~/.copilot/skills/` | [D1] |
| Skill folders, Local | The two above, plus `.claude/skills/` and `.agents/skills/` in the project and the profile | [D1] |
| Skills | Name and description are used for matching; the body loads when the skill is triggered, other files when referenced | [D1] |
| `disable-model-invocation: true` | Not loaded automatically; still a slash command | [D1] |
| Whether a manual-only skill's description costs context | Not stated | [unknown] |
| Duplicate personal or project skill names | Which copy wins is not stated | [unknown] |
| Linked skill folders | Symlinks and junctions are not covered | [unknown] |
| Instructions | `.github/copilot-instructions.md`, `AGENTS.md` (including nested ones), `.github/instructions/**/*.instructions.md`, `~/.copilot/copilot-instructions.md`, `~/.copilot/instructions/` | [D2] |
| `applyTo` | Comma-separated globs relative to the workspace root; `**` means all files; there is no default | [D2] |
| Local instruction settings | `chat.useAgentsMdFile`, `chat.useNestedAgentsMdFiles`, `chat.useClaudeMdFile` and others change what Local loads | [D2] |
| Custom agents | `.github/agents/`, `.claude/agents/`, `~/.copilot/agents/`, `~/.claude/agents/`; the selected agent's body is added to the instructions | [D4] |
| What agents cost before selection | Not stated | [unknown] |
| `.github/chatmodes/` | Not covered by the pages read | [unknown] |
| Prompt files | `.github/prompts/*.prompt.md` and the VS Code profile; run only in Local, by `/` command | [D3] |
| Hooks (preview) | `.github/hooks/*.json`, `~/.copilot/hooks/`, Copilot settings files and `.claude/settings*.json` | [D6] |
| MCP servers | `.mcp.json` and `~/.copilot/mcp-config.json`; `.vscode/mcp.json` is the older Local format | [D7] |
| MCP tool context cost | Not established | [unknown] |

## Reversible fixes

- Narrow an `applyTo` pattern so a file stops loading on every request [D2].
- Set `disable-model-invocation: true` to stop a skill loading automatically [D1]. The same
  file may be read by other tools, so check them first [unknown].

## Script coverage gaps

Not scanned [script], though the tool may load them:

- `~/.copilot/copilot-instructions.md`, `~/.copilot/instructions/`, nested `AGENTS.md` and
  `CLAUDE.md` [D2].
- Agents in `.claude/agents/`, `~/.copilot/agents/` and `~/.claude/agents/` [D4].
- The repository's `.mcp.json` [D7].
- Hook files in `.github/hooks/` and `~/.copilot/hooks/`, and hooks in Copilot or Claude
  settings files [D6].
- VS Code profile prompts, agents and extra locations set in VS Code settings [D3, D4].

States to correct by hand:

- `.claude/skills/` and `.agents/skills/` are `unknown` [script]; resolve them from the
  session type [D1].

## Sources

- D1: https://code.visualstudio.com/docs/agent-customization/agent-skills
- D2: https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference
- D3: https://code.visualstudio.com/docs/copilot/customization/prompt-files
- D4: https://code.visualstudio.com/docs/copilot/customization/custom-agents
- D5: https://code.visualstudio.com/docs/agents/agent-troubleshooting/chat-debug-view
- D6: https://code.visualstudio.com/docs/copilot/customization/hooks
- D7: https://code.visualstudio.com/docs/agents/reference/mcp-configuration
