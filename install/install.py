"""Install this repository's skills into your user profile. Previews unless --apply.

Reads only local files. An existing skill that differs is a conflict and is left alone;
--replace moves it to a backup folder first.
"""

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "skills"

# Profile skill folders, from each tool's docs. See docs/install.md.
DESTINATIONS = {
    "claude": ".claude/skills",
    "copilot": ".copilot/skills",
    "antigravity": ".gemini/config/skills",
}
# VS Code Local sessions read all of these, so one skill in two of them may be listed twice.
VSCODE_LOCAL_FOLDERS = (".copilot/skills", ".claude/skills", ".agents/skills")
# These may move a tool's profile folder. This installer does not follow them.
PROFILE_VARIABLES = {"claude": "CLAUDE_CONFIG_DIR", "copilot": "COPILOT_HOME"}
# Outside every skills folder, so a backup is never listed as a skill.
BACKUPS = ".kmforge/backups"
CACHES = ("__pycache__", "*.pyc")


def is_link(path):
    """True for a symlink or a Windows junction, including a broken one."""
    try:
        os.readlink(path)
    except OSError:
        return False
    return True


def contents(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and path.suffix != ".pyc" and "__pycache__" not in path.parts
    }


def status(source, target, mode):
    """One of: install, up to date, conflict, blocked."""
    if not os.path.lexists(target):
        return "install"
    if is_link(target):
        same = mode == "junction" and target.resolve() == source.resolve()
        return "up to date" if same else "conflict"
    if target.exists() and os.path.samefile(source, target):
        return "up to date"
    # Moving a folder that holds the source would move the source with it.
    if source.resolve().is_relative_to(target.resolve()):
        return "blocked"
    if mode == "copy" and target.is_dir() and contents(source) == contents(target):
        return "up to date"
    return "conflict"


def remove_staged(path):
    if is_link(path):
        # Removes the link only. A recursive delete could reach the source.
        os.rmdir(path) if sys.platform == "win32" else os.unlink(path)
    elif path.exists():
        shutil.rmtree(path)


def back_up(home, tool, target):
    root = home / BACKUPS
    stamp = time.strftime("%Y%m%d-%H%M%S")
    number = 1
    while (root / f"{stamp}-{number}" / tool / target.name).parent.exists():
        number += 1
    backup = root / f"{stamp}-{number}" / tool / target.name
    backup.parent.mkdir(parents=True)
    # rename moves a junction itself, and fails rather than copying across drives.
    os.rename(target, backup)
    return backup


def place(source, target, mode, home, tool):
    """Build the new skill beside its target, then move it in. Return any backup path."""
    target.parent.mkdir(parents=True, exist_ok=True)
    staged = target.parent / f".{target.name}.kmforge-staging"
    if os.path.lexists(staged):
        raise OSError(f"leftover staging folder, check and remove it: {staged}")
    backup = None
    try:
        if mode == "junction":
            import _winapi
            _winapi.CreateJunction(str(source.resolve()), str(staged))
        else:
            shutil.copytree(source, staged, ignore=shutil.ignore_patterns(*CACHES))
        if os.path.lexists(target):
            backup = back_up(home, tool, target)
        try:
            os.rename(staged, target)
        except OSError:
            if backup:
                os.rename(backup, target)
            raise
    finally:
        remove_staged(staged)
    return backup


def warnings(tools, names, home):
    found = []
    for tool in tools:
        variable = PROFILE_VARIABLES.get(tool)
        if variable and os.environ.get(variable):
            found.append(f"{variable} is set; this installer ignores it and uses "
                         f"{home / DESTINATIONS[tool]}")
    for name in names:
        folders = {f for f in VSCODE_LOCAL_FOLDERS if os.path.lexists(home / f / name)}
        planned = {DESTINATIONS[t] for t in tools} & set(VSCODE_LOCAL_FOLDERS)
        folders |= planned
        if planned and len(folders) > 1:
            found.append(f"VS Code Local sessions may list {name} twice: it would be "
                         f"in {', '.join(sorted(folders))}")
    return found


def main(argv=None, source=SOURCE):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("skills", nargs="*", help="skill names (default: all)")
    parser.add_argument("--tool", action="append", required=True, choices=DESTINATIONS,
                        help="repeat for more than one tool")
    parser.add_argument("--mode", choices=("copy", "junction"), default="copy")
    parser.add_argument("--apply", action="store_true", help="make the changes")
    parser.add_argument("--replace", action="store_true",
                        help="back up and replace conflicting skills")
    parser.add_argument("--home", default=str(Path.home()), help="user profile folder")
    args = parser.parse_args(argv)

    home = Path(args.home).resolve()
    if not home.is_dir():
        parser.error(f"not a folder: {home}")
    if args.mode == "junction" and sys.platform != "win32":
        parser.error("junction mode needs Windows")
    available = sorted(p.parent.name for p in Path(source).glob("*/SKILL.md"))
    unknown = [name for name in args.skills if name not in available]
    if unknown:
        parser.error(f"unknown skill: {', '.join(unknown)}; "
                     f"available: {', '.join(available)}")
    names = list(dict.fromkeys(args.skills)) or available
    tools = list(dict.fromkeys(args.tool))

    print(f"{'Applying' if args.apply else 'Preview (nothing is changed)'}, "
          f"mode: {args.mode}")
    for warning in warnings(tools, names, home):
        print(f"warning: {warning}")
    unresolved = 0
    for tool in tools:
        for name in names:
            skill, target = Path(source) / name, home / DESTINATIONS[tool] / name
            state = status(skill, target, args.mode)
            replacing = state == "conflict" and args.replace
            action = "replace" if replacing else state
            print(f"{action:<10}  {tool:<11}  {target}")
            if state == "blocked" or (state == "conflict" and not replacing):
                unresolved += 1
                continue
            if not args.apply or state == "up to date":
                continue
            try:
                backup = place(skill, target, args.mode, home, tool)
            except OSError as error:
                unresolved += 1
                print(f"  failed: {error}")
                continue
            if backup:
                print(f"  backup: {backup}")
    if unresolved:
        print(f"{unresolved} not installed. A conflict is kept unless you add --replace; "
              "blocked means the destination holds the source.")
    if not args.apply:
        print("Add --apply to make these changes.")
    return 1 if unresolved else 0


if __name__ == "__main__":
    sys.exit(main())
