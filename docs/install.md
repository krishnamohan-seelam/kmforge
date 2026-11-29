# install

Installs this repository's skills into the user profile. Source: `install/install.py`.
Tests: `tests/install/`. Needs Python 3.11 or later; standard library only.

## Use

```powershell
python install/install.py --tool claude                    # preview
python install/install.py --tool claude --apply            # install every skill
python install/install.py context-audit --tool claude --tool antigravity --apply
```

| Option | Effect |
| --- | --- |
| `--tool` | Required; repeat for more tools |
| `--mode copy` (default) | A fixed copy; rerun with `--replace` after the source changes |
| `--mode junction` | Windows only. A link to this checkout, so edits, pulls and branch switches take effect without reinstalling. Moving the repository breaks it |
| `--apply` | Make the changes shown in the preview |
| `--replace` | Move a conflicting skill to `~/.kmforge/backups/`, then install |
| `--home` | Use another profile folder |

| Result | Meaning |
| --- | --- |
| `install` | Nothing is at the destination |
| `up to date` | Nothing to do |
| `conflict` | Something different is there. It is kept unless `--replace` is given |
| `replace` | The conflict will be backed up and replaced |
| `blocked` | The destination folder holds the source. Never moved |

The exit code is 1 if any skill is `blocked`, an unresolved `conflict` or failed to install.
A preview with `--replace` lists what would be replaced.

## Tool support

| Tool | Destination | Copy | Junction |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/skills/` | documented [1] | unknown (symlinks are documented) [1] |
| GitHub Copilot in VS Code | `~/.copilot/skills/` | documented [2] | unknown |
| Antigravity | `~/.gemini/config/skills/` | documented [3] | unknown |

Nothing is marked tested: no tool has loaded an installed skill yet (milestone S4 of
[context-audit](context-audit.md)). The installer's own file operations, junctions
included, are tested in temporary folders on Windows.

## Remove or restore

- Copy: delete the skill's folder.
- Junction: remove the link only, with `cmd /c rmdir "<path>"` and no `/s`. A recursive
  delete through a junction can delete the files in this repository.
- Restore: remove the installed skill, then move the backup to where it was.

## Limits

- VS Code Local sessions read the Claude, Copilot and `.agents` profile folders [2]. The
  installer warns about a possible double listing and does not choose for you.
- `CLAUDE_CONFIG_DIR` and `COPILOT_HOME` are not followed; the installer warns when the
  one for a chosen tool is set.
- If a skills folder is linked to another drive, `--replace` fails and leaves the existing
  skill in place.
- An interrupted run can leave a `.<name>.kmforge-staging` folder in a skills folder. The
  next run reports it; check it and remove it.

## Design

- Preview is the default, so a change always takes `--apply`.
- Local files only. Git handles download and updates, so an update can be reviewed first.
- A new skill is built beside its destination and then renamed into place; if that fails,
  a replaced skill is moved back.
- Backups sit outside every skills folder, so no tool lists them.

## Sources (read 2026-11-29)

1. https://code.claude.com/docs/en/skills
2. https://code.visualstudio.com/docs/agent-customization/agent-skills
3. https://antigravity.google/docs/skills?app=antigravity-ide
