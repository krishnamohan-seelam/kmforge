# AGENTS.md — kmforge

KrishnaMohan's skills, agents, hooks and prompts for AI coding tools.

## Layout

| Path | Holds |
| --- | --- |
| `skills/<name>/` | One skill: only what gets installed |
| `tests/<name>/` | Its tests |
| `docs/<name>.md` | Its plan, design notes and sources. Read it before working on that item |

Add `agents/`, `hooks/`, `prompts/` or `install/` with the first file that belongs there.

## Commands

```bash
python -m pytest -q                  # everything
python -m pytest tests/<name> -q     # one item
```

## Rules

- State which tools each item works with. Formats differ between tools, so mark support as
  tested, documented or unknown.
- Secrets, `.env` files and audit reports stay out of the repo.
- Tests use temporary folders, never the real user profile.
- Tests first for code. Finish with the test command and its output.
- One milestone per session.
