import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "context-audit" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import measure  # noqa: E402

SECRET = "SENTINEL-do-not-print"


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def skill(root, folder, name, description="Does a thing.", extra="", body="Body.\n"):
    header = f"---\nname: {name}\ndescription: {description}\n{extra}---\n"
    return write(root, f"{folder}/{name}/SKILL.md", header + body)


@pytest.fixture
def dirs(tmp_path):
    repo, home = tmp_path / "repo", tmp_path / "home"
    repo.mkdir()
    home.mkdir()
    return repo, home


def find(report, name, kind="skill"):
    matches = [i for i in report["items"] if i["name"] == name and i["kind"] == kind]
    assert len(matches) == 1, matches
    return matches[0]


# header parsing

@pytest.mark.parametrize(
    "header",
    [
        "description: one two",
        'description: "one two"',
        "description: 'one two'",
        "description: >-\n  one\n  two",
        "description: one\n  two",
    ],
)
def test_description_styles(header):
    assert measure.frontmatter(f"---\n{header}\n---\nbody")["description"] == "one two"


def test_header_with_bom_and_crlf():
    text = '﻿---\r\napplyTo: "**/*.py"\r\n---\r\nbody'
    assert measure.frontmatter(text)["applyTo"] == "**/*.py"


def test_header_like_lines_in_body_are_ignored():
    text = '---\ndescription: d\n---\napplyTo: "**"\n'
    assert "applyTo" not in measure.frontmatter(text)


# sizes and hidden skills

def test_listed_skill_costs_name_and_description_only(dirs):
    repo, home = dirs
    path = skill(home, ".claude/skills", "alpha", "x" * 100, body="y" * 4000)
    item = find(measure.audit("claude", repo, home), "alpha")
    assert item["state"] == "always"
    assert item["loaded_chars"] == len("alpha") + 100
    assert item["file_chars"] == len(path.read_text(encoding="utf-8"))


def test_hidden_skill_costs_nothing_in_claude(dirs):
    repo, home = dirs
    skill(home, ".claude/skills", "quiet", extra="disable-model-invocation: true\n")
    item = find(measure.audit("claude", repo, home), "quiet")
    assert (item["state"], item["loaded_chars"]) == ("on_demand", 0)


def test_hidden_flag_is_unknown_in_antigravity(dirs):
    repo, home = dirs
    skill(repo, ".agents/skills", "quiet", extra="disable-model-invocation: true\n")
    assert find(measure.audit("antigravity", repo, home), "quiet")["state"] == "unknown"


@pytest.mark.parametrize(
    "override, state, chars",
    [
        ("off", "not_loaded", 0),
        ("user-invocable-only", "on_demand", 0),
        ("name-only", "always", len("alpha")),
    ],
)
def test_claude_skill_overrides(dirs, override, state, chars):
    repo, home = dirs
    skill(home, ".claude/skills", "alpha")
    write(repo, ".claude/settings.local.json",
          json.dumps({"skillOverrides": {"alpha": override}}))
    item = find(measure.audit("claude", repo, home), "alpha")
    assert (item["state"], item["loaded_chars"]) == (state, chars)


def test_synced_skills_are_unknown_when_sync_is_off(dirs):
    repo, home = dirs
    skill(home, ".claude/skills/synced/set", "cloud")
    write(home, ".claude/settings.json", '{"syncClaudeAiSkills": false}')
    assert find(measure.audit("claude", repo, home), "cloud")["state"] == "unknown"


def test_agents_folder_is_not_loaded_by_claude(dirs):
    repo, home = dirs
    skill(repo, ".agents/skills", "other")
    assert find(measure.audit("claude", repo, home), "other")["state"] == "not_loaded"


# instructions and rules

@pytest.mark.parametrize(
    "header, state",
    [
        ('applyTo: "**"', "always"),
        ('applyTo: "**/*.py"', "conditional"),
        ("description: d", "on_demand"),
    ],
)
def test_copilot_instruction_states(dirs, header, state):
    repo, home = dirs
    write(repo, ".github/instructions/a.instructions.md", f"---\n{header}\n---\nrule")
    report = measure.audit("copilot", repo, home)
    assert find(report, "a.instructions.md", "instruction")["state"] == state


@pytest.mark.parametrize(
    "text, state",
    [
        ("---\ntrigger: always_on\n---\nr", "always"),
        ("---\ntrigger: glob\nglobs: '*.py'\n---\nr", "conditional"),
        ("---\ntrigger: manual\n---\nr", "on_demand"),
        ("no header", "not_loaded"),
        ("---\ntrigger: alwaysOn\n---\nr", "not_loaded"),
    ],
)
def test_antigravity_rule_states(dirs, text, state):
    repo, home = dirs
    write(repo, ".agents/rules/r.md", text)
    report = measure.audit("antigravity", repo, home)
    assert find(report, "r.md", "instruction")["state"] == state


def test_antigravity_flags_oversized_rule_file(dirs):
    repo, home = dirs
    write(repo, "AGENTS.md", "a" * 24001)
    report = measure.audit("antigravity", repo, home)
    assert any("24,000" in warning for warning in report["warnings"])


def test_totals_separate_always_from_conditional(dirs):
    repo, home = dirs
    write(repo, "AGENTS.md", "a" * 400)
    write(repo, ".github/instructions/p.instructions.md",
          '---\napplyTo: "**/*.py"\n---\n')
    totals = measure.audit("copilot", repo, home)["totals"]
    assert totals["always"] == {"count": 1, "loaded_chars": 400, "est_tokens": 100}
    assert totals["conditional"]["count"] == 1


# duplicates

@pytest.mark.parametrize("second_body, identical", [("same", True), ("changed", False)])
def test_duplicate_skills(dirs, second_body, identical):
    repo, home = dirs
    skill(repo, ".github/skills", "twin", body="same")
    skill(home, ".copilot/skills", "twin", body=second_body)
    (duplicate,) = measure.audit("copilot", repo, home)["duplicates"]
    assert (duplicate["name"], duplicate["identical"]) == ("twin", identical)
    assert len(duplicate["paths"]) == 2


# safety

def build_secrets(repo, home):
    settings = {
        "env": {"API_KEY": SECRET},
        "hooks": {"PreToolUse": [{"hooks": [{"command": SECRET}]}]},
    }
    write(home, ".claude/settings.json", json.dumps(settings))
    server = {"github": {"env": {"TOKEN": SECRET}}}
    write(repo, ".mcp.json", json.dumps({"mcpServers": server}))
    write(home, ".copilot/mcp-config.json", json.dumps({"mcpServers": server}))
    write(repo, ".vscode/mcp.json", f'{{ broken "{SECRET}"')
    skill(home, ".claude/skills", "alpha", description=SECRET, body=SECRET)
    write(repo, "AGENTS.md", SECRET)


@pytest.mark.parametrize("tool", measure.TOOLS)
def test_no_contents_or_setting_values_in_output(dirs, tool):
    repo, home = dirs
    build_secrets(repo, home)
    assert SECRET not in json.dumps(measure.audit(tool, repo, home))


def test_hooks_and_servers_are_reported_by_name(dirs):
    repo, home = dirs
    build_secrets(repo, home)
    report = measure.audit("claude", repo, home)
    assert find(report, "PreToolUse", "hook")["state"] == "unknown"
    assert find(report, "github", "mcp_server")["state"] == "unknown"


def test_unreadable_config_is_warned_about(dirs):
    repo, home = dirs
    build_secrets(repo, home)
    warnings = measure.audit("copilot", repo, home)["warnings"]
    assert any("mcp.json" in warning for warning in warnings)


def test_jsonc_comments_and_trailing_commas(dirs):
    repo, home = dirs
    write(repo, ".vscode/mcp.json",
          '{\n // note\n "servers": {"web": {"url": "http://x"},},\n}')
    report = measure.audit("copilot", repo, home)
    assert find(report, "web", "mcp_server")


def snapshot(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file()
    }


def test_command_line_runs_and_changes_no_files(dirs, tmp_path):
    repo, home = dirs
    build_secrets(repo, home)
    before = snapshot(tmp_path)
    for tool in measure.TOOLS:
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "measure.py"), "--tool", tool,
             "--repo", str(repo), "--home", str(home)],
            capture_output=True, text=True, check=True,
        )
        assert json.loads(result.stdout)["tool"] == tool
        assert SECRET not in result.stdout + result.stderr
    assert snapshot(tmp_path) == before
