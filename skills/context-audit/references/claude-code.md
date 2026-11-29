# Claude Code

Documentation read 2026-11-29. Behaviour can differ by version.

## Context figure

- `/context` gives a live breakdown by category, including loaded CLAUDE.md and memory
  files [D3]. Its Skills row is the listing size after the budget is applied [D1].
- `/doctor` estimates the skill listing's cost [D1]. `/skill-doctor` shows each skill's cost
  and use, leaves out bundled and enterprise skills, and is not available in every session
  [D1].

## What loads

| Item | Behaviour | Tag |
| --- | --- | --- |
| Skills | Names and descriptions are listed; the body loads on invocation | [D1] |
| Skill listing limits | Each entry's text is capped at 1,536 characters. The budget is 1% of the context window; past it, descriptions of the least used skills are dropped | [D1] |
| `disable-model-invocation: true` | Description stays out of context; the body loads when the user invokes it | [D1] |
| `user-invocable: false` | Blocks user invocation only; the model can still invoke the skill | [D1] |
| CLAUDE.md, CLAUDE.local.md | Files in the working directory and above load at launch; subfolder files load when files there are used | [D2] |
| `@` imports | Imported files load with the file that imports them, up to four hops | [D2] |
| AGENTS.md | Read when no project or local CLAUDE.md is in the working directory or above, unless the "Project instructions" setting says otherwise. Needs v2.1.277 or later | [D2] |
| `.claude/rules/` | Without `paths`, loads at launch; with `paths`, loads when a matching file is used | [D2] |
| Auto memory | The first 200 lines or 25KB of `MEMORY.md` | [D2] |
| Subagents | Descriptions are in the main context; the prompt body loads when the subagent runs | [D4] |
| MCP tools | Deferred by default and loaded on demand. `alwaysLoad`, `ENABLE_TOOL_SEARCH`, older models and some deployments change this | [D5] |
| Hooks | Some events can add text to context, for example `SessionStart` and `UserPromptSubmit`; added strings are capped at 10,000 characters | [D6] |
| `.agents/skills/` | The skills page does not mention it. The script reports `not_loaded`; treat that as unconfirmed | [unknown] |
| Windows junctions | Not covered. Symlinked skill folders are followed, and one target loads once | [D1] |

## Reversible fixes

- `skillOverrides` in settings: `name-only` lists the name alone, `user-invocable-only`
  hides the skill from the model, `off` also hides it from the user. It does not apply to
  plugin skills; manage those with `/plugin` [D1].
- Skills synced from claude.ai live in `~/.claude/skills/synced/`. Turn one off on
  claude.ai, because a later sync can undo local edits or deletion [D1].
- `syncClaudeAiSkills: false` in user settings stops syncing; the next start moves synced
  skills to `~/.claude/skills/.trash/` [D1].
- `claudeMdExcludes` skips matching CLAUDE.md files, except managed ones [D2].

## Script coverage gaps

Not scanned [script], though the tool may load them:

- `.claude/CLAUDE.md`, `CLAUDE.local.md`, files above the repository root, managed files,
  `@` imports and auto memory [D2].
- Skills in subfolders or parent folders, `.claude/commands/`, and plugin or enterprise
  skills [D1].
- Agent files in subfolders of `.claude/agents/`, and in parent folders [D4].
- MCP servers in `~/.claude.json` [D5].
- `.claude/AGENTS.md`, and AGENTS.md files above the repository root [D2].

States and sizes to correct by hand:

- AGENTS.md: the script takes the repository root as the working directory, and reads
  "Project instructions" from `~/.claude/settings.json` only [script]. The setting can also
  come from `--settings` or managed settings. Older versions, some sessions and a disabled
  plugin read CLAUDE.md only [D2].
- `claudeMdExcludes` is ignored [script], so an excluded file may still be counted or
  affect the AGENTS.md state [D2].
- Under `managed-only`, only the AGENTS.md state changes [script]; user and project
  CLAUDE.md files and rules without `paths` are excluded at launch too [D2].
- Skill totals ignore the entry cap, the listing budget and `when_to_use` [script], so they
  can be too high or too low [D1].

## Sources

- D1: https://code.claude.com/docs/en/skills
- D2: https://code.claude.com/docs/en/memory
- D3: https://code.claude.com/docs/en/context-window
- D4: https://code.claude.com/docs/en/sub-agents
- D5: https://code.claude.com/docs/en/mcp
- D6: https://code.claude.com/docs/en/hooks
