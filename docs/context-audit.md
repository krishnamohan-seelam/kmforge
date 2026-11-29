# context-audit

A skill that audits what bloats a coding agent's context, for Claude Code, GitHub Copilot
and Antigravity. Source: `skills/context-audit/`. Tests: `tests/context-audit/`.

```bash
python -m pytest tests/context-audit -q
python skills/context-audit/scripts/measure.py --tool claude --repo <path>
```

## Rules

- `measure.py` uses the standard library only and is read-only.
- Output holds names, paths, states and sizes. File bodies, descriptions, setting values
  and transcript text stay out of it.
- A tool's load behaviour is marked documented, observed or `unknown`. Cite the doc for a
  documented claim.
- Tests build a fake repo and a fake home in `tmp_path`.

## Milestones

| ID | Work | Done when | Status |
| --- | --- | --- | --- |
| S1 | Tests, then `measure.py` | Tests pass for sizes, hidden skills, header parsing, duplicates, no secret output, no file changes | done |
| S2 | `SKILL.md` and `references/{claude-code,copilot,antigravity}.md` | Format is valid; each tool claim is cited or marked observed or unknown; the script's coverage gaps are stated | done |
| S3 | Repo-wide [installer](install.md) in `install/` with preview mode (Windows junctions or copies) | Never silently overwrites; tests pass in temporary folders | done |
| S4 | Read-only audit in all three tools | Each finds and runs the skill, none lists it twice, junctions work | todo |

Decided 2026-11-29: S3 installs the skill personally (in the user profile), not per repo.

For S3: VS Code Local sessions read both the Claude and Copilot profile skill folders, so
installing to both may list the skill twice (S4 requires one listing). No doc read for S2
says any of the three tools follows Windows junctions.

Out of scope for v1: automatic fixes, scheduled runs, Codex support, exact token counting.

## Open after S2

Reading the docs for S2 showed that `measure.py` disagrees with them in places. Each
reference lists what remains under "Script coverage gaps".

- Fixed 2026-11-29: Claude AGENTS.md and rules, Antigravity `glob`, Copilot `applyTo` lists.
- Not yet scheduled: widen what is scanned, starting with Copilot's `.mcp.json`.

## Skill design (S2)

- Manual-only: `disable-model-invocation: true`. No Antigravity equivalent was found, so keep
  the description short.
- `SKILL.md` holds the shared workflow; each tool reference is read only for that tool.
- Workflow: scope → inventory → measure → judge → report and stop → apply approved fixes
  with backup → verify in a new session.
- Lessons to build in:
  - Installed is not loaded: count descriptions, bodies and hidden skills separately.
  - No recorded use is not proof: say what history was checked and how far back it goes.
  - Record the tool's own context figure before editing.
  - Before editing, check references, ignore status and line endings; back up what git
    cannot restore.
  - A change made for one tool can affect another that reads the same file.

## Sources (read 2026-11-29)

- Claude Code skills: https://code.claude.com/docs/en/skills
- VS Code skills: https://code.visualstudio.com/docs/agent-customization/agent-skills
- Antigravity skills: https://antigravity.google/docs/skills?app=antigravity-ide
- Antigravity rules: https://antigravity.google/docs/rules
- Agent Skills spec: https://agentskills.io/specification.md

Claims about tool behaviour are cited in `skills/context-audit/references/`. The spec does
not list `disable-model-invocation`; Claude Code and VS Code document it.
