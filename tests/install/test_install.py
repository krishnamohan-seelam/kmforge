import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

INSTALL = Path(__file__).resolve().parents[2] / "install"
sys.path.insert(0, str(INSTALL))

import install  # noqa: E402

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows junctions")
MODES = ["copy", pytest.param("junction", marks=windows_only)]


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


@pytest.fixture
def dirs(tmp_path):
    """A fake skills folder and a fake home. Never the real repository or profile."""
    source, home = tmp_path / "repo" / "skills", tmp_path / "home"
    home.mkdir()
    for name in ("alpha", "beta"):
        write(source, f"{name}/SKILL.md", f"---\nname: {name}\n---\n")
    write(source, "alpha/scripts/run.py", "print(1)\n")
    write(source, "alpha/scripts/__pycache__/run.pyc", "cache")
    write(source, "not-a-skill/notes.md", "x")
    return source, home


def run(dirs, *args):
    source, home = dirs
    return install.main([*args, "--home", str(home)], source=source)


def snapshot(root):
    """Every path under root with a content hash; links are not followed."""
    found = {}
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            path = Path(folder) / name
            key = path.relative_to(root).as_posix()
            if install.is_link(path):
                found[key] = "link"
                if name in folders:
                    folders.remove(name)
            elif path.is_file():
                found[key] = hashlib.sha256(path.read_bytes()).hexdigest()
            else:
                found[key] = "folder"
    return found


@pytest.mark.parametrize(
    "tool, folder",
    [("claude", ".claude/skills"), ("copilot", ".copilot/skills"),
     ("antigravity", ".gemini/config/skills")],
)
def test_each_tool_installs_into_its_profile_folder(dirs, tool, folder):
    _, home = dirs
    assert run(dirs, "--tool", tool, "--apply") == 0
    assert sorted(p.name for p in (home / folder).iterdir()) == ["alpha", "beta"]
    assert (home / folder / "alpha/scripts/run.py").is_file()


def test_copy_leaves_out_python_caches(dirs):
    _, home = dirs
    run(dirs, "--tool", "claude", "--apply")
    assert not list(home.rglob("__pycache__"))


def test_named_skill_only(dirs):
    _, home = dirs
    run(dirs, "beta", "--tool", "claude", "--apply")
    assert [p.name for p in (home / ".claude/skills").iterdir()] == ["beta"]


@pytest.mark.parametrize("name", ["missing", "not-a-skill", "../skills/alpha"])
def test_unknown_skill_is_rejected_and_nothing_changes(dirs, tmp_path, name):
    before = snapshot(tmp_path)
    with pytest.raises(SystemExit):
        run(dirs, name, "--tool", "claude", "--apply")
    assert snapshot(tmp_path) == before


def test_tool_is_required(dirs):
    with pytest.raises(SystemExit):
        run(dirs, "--apply")


# preview

@pytest.mark.parametrize("extra", [[], ["--replace"], ["--mode", "junction"]])
def test_preview_changes_nothing(dirs, tmp_path, capsys, extra):
    if "junction" in extra and sys.platform != "win32":
        pytest.skip("Windows junctions")
    write(dirs[1], ".claude/skills/alpha/SKILL.md", "mine")
    before = snapshot(tmp_path)
    run(dirs, "--tool", "claude", *extra)
    out = capsys.readouterr().out
    assert "Preview" in out and "alpha" in out and "beta" in out
    assert snapshot(tmp_path) == before


# never overwrite silently

@pytest.mark.parametrize("mode", MODES)
def test_different_existing_skill_is_kept(dirs, capsys, mode):
    _, home = dirs
    mine = write(home, ".claude/skills/alpha/SKILL.md", "mine")
    assert run(dirs, "--tool", "claude", "--mode", mode, "--apply") == 1
    assert mine.read_text() == "mine"
    assert "conflict" in capsys.readouterr().out
    # Other skills are still installed.
    assert (home / ".claude/skills/beta/SKILL.md").is_file()


@pytest.mark.parametrize("change", ["edit", "extra", "missing"])
def test_changed_copy_is_a_conflict(dirs, change):
    _, home = dirs
    run(dirs, "--tool", "claude", "--apply")
    installed = home / ".claude/skills/alpha"
    if change == "edit":
        write(installed, "SKILL.md", "edited")
    elif change == "extra":
        write(installed, "notes.md", "mine")
    else:
        (installed / "scripts/run.py").unlink()
    before = snapshot(home)
    assert run(dirs, "--tool", "claude", "--apply") == 1
    assert snapshot(home) == before


def test_a_file_in_the_way_is_a_conflict(dirs):
    _, home = dirs
    path = write(home, ".claude/skills/alpha", "a file")
    assert run(dirs, "--tool", "claude", "--apply") == 1
    assert path.read_text() == "a file"


@pytest.mark.parametrize("mode", MODES)
def test_installing_twice_changes_nothing(dirs, tmp_path, mode):
    run(dirs, "--tool", "claude", "--mode", mode, "--apply")
    # Caches made by running an installed script are not a difference.
    write(dirs[1], ".claude/skills/beta/__pycache__/x.pyc", "cache")
    before = snapshot(tmp_path)
    assert run(dirs, "--tool", "claude", "--mode", mode, "--apply") == 0
    assert snapshot(tmp_path) == before


# replace

def test_replace_backs_up_outside_the_skills_folders(dirs):
    source, home = dirs
    write(home, ".claude/skills/alpha/SKILL.md", "mine")
    assert run(dirs, "--tool", "claude", "--replace", "--apply") == 0
    installed = home / ".claude/skills/alpha/SKILL.md"
    assert installed.read_bytes() == (source / "alpha/SKILL.md").read_bytes()
    (backup,) = (home / install.BACKUPS).rglob("SKILL.md")
    assert backup.read_text() == "mine"
    assert sorted(p.name for p in (home / ".claude/skills").iterdir()) == [
        "alpha", "beta"]


def test_each_replace_keeps_its_own_backup(dirs):
    _, home = dirs
    for text in ("first", "second"):
        write(home, ".claude/skills/alpha/SKILL.md", text)
        run(dirs, "alpha", "--tool", "claude", "--replace", "--apply")
    backups = (home / install.BACKUPS).rglob("SKILL.md")
    assert sorted(p.read_text() for p in backups) == ["first", "second"]


def test_failed_copy_leaves_the_existing_skill_in_place(dirs, monkeypatch):
    _, home = dirs
    mine = write(home, ".claude/skills/alpha/SKILL.md", "mine")

    def fail(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(install.shutil, "copytree", fail)
    assert run(dirs, "alpha", "--tool", "claude", "--replace", "--apply") == 1
    assert mine.read_text() == "mine"


# junctions

@windows_only
def test_junction_points_at_the_source(dirs):
    source, home = dirs
    assert run(dirs, "--tool", "claude", "--mode", "junction", "--apply") == 0
    link = home / ".claude/skills/alpha"
    assert install.is_link(link)
    assert link.resolve() == (source / "alpha").resolve()


@windows_only
@pytest.mark.parametrize("first, second", [("junction", "copy"), ("copy", "junction")])
def test_changing_mode_needs_replace(dirs, first, second):
    source, home = dirs
    run(dirs, "alpha", "--tool", "claude", "--mode", first, "--apply")
    args = ("alpha", "--tool", "claude", "--mode", second, "--apply")
    assert run(dirs, *args) == 1
    assert run(dirs, *args, "--replace") == 0
    assert install.is_link(home / ".claude/skills/alpha") == (second == "junction")
    assert (source / "alpha/scripts/run.py").is_file()


@windows_only
@pytest.mark.parametrize("target_exists", [True, False])
def test_link_elsewhere_is_replaced_without_touching_its_target(
        dirs, tmp_path, target_exists):
    import _winapi
    source, home = dirs
    other = tmp_path / "other"
    mine = write(other, "SKILL.md", "mine")
    (home / ".claude/skills").mkdir(parents=True)
    _winapi.CreateJunction(str(other), str(home / ".claude/skills/alpha"))
    if not target_exists:
        mine.unlink()
        other.rmdir()
    args = ("alpha", "--tool", "claude", "--apply")
    assert run(dirs, *args) == 1
    assert run(dirs, *args, "--replace") == 0
    assert not install.is_link(home / ".claude/skills/alpha")
    if target_exists:
        assert mine.read_text() == "mine"


@windows_only
def test_never_moves_the_source_reached_through_a_linked_skills_folder(dirs, tmp_path):
    import _winapi
    source, home = dirs
    (home / ".claude").mkdir()
    _winapi.CreateJunction(str(source), str(home / ".claude/skills"))
    before = snapshot(tmp_path)
    assert run(dirs, "--tool", "claude", "--replace", "--apply") == 0
    assert snapshot(tmp_path) == before


def test_never_moves_a_destination_that_holds_the_source(tmp_path, capsys):
    """The repository was cloned into the folder the skill would be installed to."""
    home = tmp_path / "home"
    source = home / ".claude/skills/alpha/skills"
    write(source, "alpha/SKILL.md", "x")
    before = snapshot(tmp_path)
    assert run((source, home), "--tool", "claude", "--replace", "--apply") == 1
    assert "blocked" in capsys.readouterr().out
    assert snapshot(tmp_path) == before


# duplicate listing

@pytest.mark.parametrize("other", [".claude/skills", ".agents/skills"])
def test_warns_when_vs_code_local_could_list_a_skill_twice(dirs, capsys, other):
    write(dirs[1], f"{other}/alpha/SKILL.md", "x")
    run(dirs, "--tool", "copilot")
    assert "twice" in capsys.readouterr().out


def test_warns_when_claude_and_copilot_are_installed_together(dirs, capsys):
    run(dirs, "--tool", "claude", "--tool", "copilot")
    assert "twice" in capsys.readouterr().out


def test_no_duplicate_warning_for_one_tool(dirs, capsys):
    run(dirs, "--tool", "claude")
    assert "twice" not in capsys.readouterr().out


def test_repeated_tool_is_planned_once(dirs):
    assert run(dirs, "--tool", "claude", "--tool", "claude", "--apply") == 0


@pytest.mark.parametrize(
    "tool, variable", [("claude", "CLAUDE_CONFIG_DIR"), ("copilot", "COPILOT_HOME")])
def test_warns_about_a_relocated_profile(dirs, capsys, monkeypatch, tool, variable):
    monkeypatch.setenv(variable, "elsewhere")
    run(dirs, "--tool", tool)
    assert variable in capsys.readouterr().out


def test_command_line_preview_of_the_real_repository(tmp_path):
    result = subprocess.run(
        [sys.executable, "-B", str(INSTALL / "install.py"), "--tool", "claude",
         "--home", str(tmp_path)],
        capture_output=True, text=True, check=True,
    )
    assert "context-audit" in result.stdout
    assert not list(tmp_path.iterdir())
