"""Inventory what one coding agent may load into context. Read-only, standard library only.

The report holds names, paths, states and sizes. It never holds file bodies,
descriptions or setting values.

States:
    always       in context on every turn
    conditional  loaded when a matching file is in play
    on_demand    loaded only when asked for or judged relevant
    not_loaded   on disk, but this tool does not load it
    unknown      the load behaviour is not established
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

TOOLS = ("claude", "copilot", "antigravity")
STATES = ("always", "conditional", "on_demand", "not_loaded", "unknown")
CHARS_PER_TOKEN = 4
RULE_FILE_LIMIT = 24_000
IMPORT_DEPTH = 4

# Any of these in the repository or above it stops Claude Code reading AGENTS.md.
CLAUDE_MD_FILES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md")
# Keys of the "Project instructions" setting; the second is the pre-v2.1.285 ID.
AGENTS_MD_PLUGINS = ("cc-plugin-agents-md@builtin", "agents-md@builtin")

# (scope, folder, load behaviour). "listed" means name and description are always loaded.
SKILL_FOLDERS = {
    "claude": [
        ("repo", ".claude/skills", "listed"),
        ("home", ".claude/skills", "listed"),
        ("repo", ".agents/skills", "not_loaded"),
    ],
    "copilot": [
        ("repo", ".github/skills", "listed"),
        ("home", ".copilot/skills", "listed"),
        # Read by some VS Code session types only.
        ("repo", ".claude/skills", "unknown"),
        ("repo", ".agents/skills", "unknown"),
        ("home", ".claude/skills", "unknown"),
        ("home", ".agents/skills", "unknown"),
    ],
    "antigravity": [
        ("repo", ".agents/skills", "listed"),
        ("repo", ".agent/skills", "listed"),
        ("home", ".gemini/config/skills", "listed"),
    ],
}

AGENT_FILES = {
    "claude": [("repo", ".claude/agents/*.md", "always"),
               ("home", ".claude/agents/*.md", "always")],
    "copilot": [("repo", ".github/agents/*.md", "unknown"),
                ("repo", ".github/chatmodes/*.md", "unknown")],
    "antigravity": [],
}

HOOK_AND_SERVER_FILES = {
    "claude": [("home", ".claude/settings.json"),
               ("repo", ".claude/settings.json"),
               ("repo", ".claude/settings.local.json"),
               ("repo", ".mcp.json")],
    "copilot": [("home", ".copilot/mcp-config.json"), ("repo", ".vscode/mcp.json")],
    "antigravity": [],
}

NOT_MEASURED = [
    "system prompt and built-in tool definitions",
    "built-in skills and agents, plugins, and account-level connectors",
    "instruction files in subfolders",
    "profile settings kept outside the paths this script reads",
]

NOT_MEASURED_BY_TOOL = {
    "claude": ["MCP servers configured outside .mcp.json and settings files"],
    "copilot": ["hook files", "VS Code user prompts and extra locations set in VS Code"],
    "antigravity": [
        "agents, hooks and MCP servers",
        "CLI-only and plugin skill folders",
        "skills.json exclusions, rules.json and parent folders of the repo",
    ],
}


def frontmatter(text):
    """Return the top-level `key: value` pairs of a file's header as strings."""
    text = text.lstrip("﻿").replace("\r\n", "\n")
    match = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.DOTALL)
    if not match:
        return {}
    fields, key = {}, None
    for line in match.group(1).split("\n"):
        top_level = re.match(r"([\w-]+):(.*)$", line)
        if top_level:
            key = top_level.group(1)
            fields[key] = [top_level.group(2).strip()]
        elif key and line[:1] in (" ", "\t"):
            fields[key].append(line.strip())
    return {name: _scalar(parts) for name, parts in fields.items()}


def _scalar(parts):
    if re.fullmatch(r"[>|][+-]?", parts[0]):
        parts = parts[1:]
    value = " ".join(part for part in parts if part)
    if value[:1] in ('"', "'"):
        end = value.find(value[0], 1)
        if end != -1:
            return value[1:end]
    return value


class Audit:
    def __init__(self, tool, repo, home):
        self.tool = tool
        self.roots = {"repo": Path(repo), "home": Path(home)}
        self.items = []
        self.warnings = []
        self._seen = set()
        self._skill_hashes = {}

    def label(self, path):
        for scope, prefix in (("repo", ""), ("home", "~/")):
            if path.is_relative_to(self.roots[scope]):
                return prefix + path.relative_to(self.roots[scope]).as_posix()
        return path.as_posix()

    def read(self, path):
        try:
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            self.warnings.append(f"could not read {self.label(path)}")
            return None

    def files(self, scope, pattern):
        """Matching files, skipping any already counted through another path."""
        for path in sorted(self.roots[scope].glob(pattern)):
            real = path.resolve()
            if path.is_file() and real not in self._seen:
                self._seen.add(real)
                yield path

    def add(self, kind, name, scope, path, state, loaded_chars=0, file_chars=0):
        self.items.append({
            "kind": kind, "name": name, "scope": scope, "path": self.label(path),
            "state": state, "loaded_chars": loaded_chars, "file_chars": file_chars,
        })

    def json_config(self, path):
        """Parse JSON that may hold comments and trailing commas."""
        if not path.is_file():
            return {}
        text = self.read(path)
        if text is None:
            return {}
        # Strings are matched first, so "//" inside a URL survives.
        string = r'"(?:\\.|[^"\\])*"'
        text = re.sub(rf"({string})|//[^\n]*|/\*.*?\*/", lambda m: m[1] or "",
                      text.lstrip("﻿"), flags=re.DOTALL)
        text = re.sub(rf"({string})|,(?=\s*[}}\]])", lambda m: m[1] or "", text)
        try:
            data = json.loads(text)
        except ValueError:
            # The parser's message can quote the file, so it is not repeated.
            self.warnings.append(f"could not parse {self.label(path)}")
            return {}
        return data if isinstance(data, dict) else {}

    def claude_settings(self):
        """Merged settings, lowest precedence first."""
        overrides, sync_off = {}, False
        for scope, relative in HOOK_AND_SERVER_FILES["claude"][:3]:
            data = self.json_config(self.roots[scope] / relative)
            if isinstance(data.get("skillOverrides"), dict):
                overrides.update(data["skillOverrides"])
            if "syncClaudeAiSkills" in data:
                sync_off = data["syncClaudeAiSkills"] is False
        return overrides, sync_off

    def scan_skills(self):
        overrides, sync_off = (
            self.claude_settings() if self.tool == "claude" else ({}, False)
        )
        folders = [(s, f"{f}/*/SKILL.md", b, False)
                   for s, f, b in SKILL_FOLDERS[self.tool]]
        if self.tool == "claude":
            folders.append(("home", ".claude/skills/synced/**/SKILL.md", "listed", True))
        for scope, pattern, behaviour, synced in folders:
            for path in self.files(scope, pattern):
                text = self.read(path)
                if text is None:
                    continue
                fields = frontmatter(text)
                name = fields.get("name") or path.parent.name
                listing = len(name) + len(fields.get("description", ""))
                hidden = fields.get("disable-model-invocation", "").lower() == "true"
                state, loaded = self.skill_state(behaviour, hidden, listing)
                if synced and sync_off:
                    state = "unknown"
                elif not synced and state != "not_loaded":
                    override = overrides.get(name)
                    if override == "off":
                        state, loaded = "not_loaded", 0
                    elif override == "user-invocable-only":
                        state, loaded = "on_demand", 0
                    elif override == "name-only" and not hidden:
                        loaded = len(name)
                self.add("skill", name, scope, path, state, loaded, len(text))
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self._skill_hashes.setdefault(name, []).append(
                    (self.label(path), digest))

    def skill_state(self, behaviour, hidden, listing):
        if behaviour == "not_loaded":
            return "not_loaded", 0
        if hidden:
            # No Antigravity doc was found for the manual-only flag.
            if self.tool == "antigravity":
                return "unknown", listing
            return "on_demand", 0
        return ("always" if behaviour == "listed" else "unknown"), listing

    def scan_agents(self):
        for scope, pattern, state in AGENT_FILES[self.tool]:
            for path in self.files(scope, pattern):
                text = self.read(path)
                if text is None:
                    continue
                fields = frontmatter(text)
                name = fields.get("name") or path.name.split(".")[0]
                listing = len(name) + len(fields.get("description", ""))
                self.add("agent", name, scope, path, state, listing, len(text))

    def instruction(self, scope, pattern, classify):
        """Add instruction files; `classify` maps a header to (state, loaded chars)."""
        for path in self.files(scope, pattern):
            text = self.read(path)
            if text is None:
                continue
            state, loaded = classify(frontmatter(text), len(text))
            self.add("instruction", path.name, scope, path, state, loaded, len(text))
            if self.tool == "antigravity" and path.stat().st_size > RULE_FILE_LIMIT:
                self.warnings.append(
                    f"{self.label(path)} is over the 24,000 byte rule file limit")

    def scan_instructions(self):
        getattr(self, f"{self.tool}_instructions")()

    def instruction_mode(self):
        """The "Project instructions" setting. Repository settings are ignored for it."""
        data = self.json_config(self.roots["home"] / ".claude/settings.json")
        for plugin in AGENTS_MD_PLUGINS:
            try:
                return data["pluginConfigs"][plugin]["options"]["instructionFiles"]
            except (KeyError, TypeError):
                pass
        return "claude-md-or-agents-md"

    def claude_md_files(self):
        """CLAUDE.md files in the repository and above that count against AGENTS.md."""
        repo = self.roots["repo"].resolve()
        # The user's own file does not count, even when the repository is under it.
        user_files = {(home.resolve() / ".claude/CLAUDE.md")
                      for home in (self.roots["home"], Path.home())}
        candidates = (folder / name for folder in (repo, *repo.parents)
                      for name in CLAUDE_MD_FILES)
        return [p for p in candidates if p.is_file() and p not in user_files]

    def imports(self, path, target, depth=IMPORT_DEPTH):
        """Whether `path` is `target`, or reaches it through `@path` imports."""
        if path.resolve() == target:
            return True
        text = self.read(path) if depth else None
        if text is None:
            return False
        # Imports in code and HTML comments are not followed.
        text = re.sub(r"^(```|~~~).*?^\1|`[^`\n]*`|<!--.*?-->", "", text,
                      flags=re.DOTALL | re.MULTILINE)
        # A backslash escapes a space in a path.
        for name in re.findall(r"(?<!\S)@((?:\\ |\S)+)", text):
            name = name.replace("\\ ", " ").rstrip(".,;:!?)")
            if name.startswith("~/"):
                found = self.roots["home"] / name[2:]
            else:
                found = path.parent / name
            if found.is_file() and self.imports(found, target, depth - 1):
                return True
        return False

    def agents_md_state(self):
        mode = self.instruction_mode()
        if mode == "managed-only":
            return "not_loaded"
        if mode == "claude-md-and-agents-md":
            return "always"
        blockers = self.claude_md_files()
        if mode != "claude-md" and not blockers:
            return "always"
        target = (self.roots["repo"] / "AGENTS.md").resolve()
        imported = any(self.imports(path, target) for path in blockers)
        return "always" if imported else "not_loaded"

    def claude_instructions(self):
        if (self.roots["repo"] / "AGENTS.md").is_file():
            self.instruction("repo", "AGENTS.md", fixed(self.agents_md_state()))
        self.instruction("repo", "CLAUDE.md", fixed("always"))
        self.instruction("home", ".claude/CLAUDE.md", fixed("always"))
        for scope in ("repo", "home"):
            self.instruction(scope, ".claude/rules/**/*.md", paths_state)

    def copilot_instructions(self):
        self.instruction("repo", "AGENTS.md", fixed("always"))
        self.instruction("repo", ".github/copilot-instructions.md", fixed("always"))
        self.instruction("repo", ".github/instructions/**/*.instructions.md",
                         apply_to_state)
        # Other files in the folder, such as misplaced prompts and logs.
        self.instruction("repo", ".github/instructions/**/*.md", fixed("unknown"))
        self.instruction("repo", ".github/prompts/*.prompt.md", fixed("on_demand"))

    def antigravity_instructions(self):
        for folder in ("", ".agents/"):
            for name in ("AGENTS.md", "GEMINI.md"):
                self.instruction("repo", folder + name, fixed("always"))
        for folder in (".gemini/", ".gemini/config/"):
            for name in ("AGENTS.md", "GEMINI.md"):
                self.instruction("home", folder + name, fixed("always"))
        self.instruction("repo", ".agents/rules/*.md", trigger_state)
        self.instruction("repo", ".agent/rules/*.md", trigger_state)
        self.instruction("home", ".gemini/config/rules/*.md", trigger_state)

    def scan_hooks_and_servers(self):
        """Report names only. Whether they add context is not established here."""
        for scope, relative in HOOK_AND_SERVER_FILES[self.tool]:
            path = self.roots[scope] / relative
            data = self.json_config(path)
            for kind, keys in (("hook", ("hooks",)),
                               ("mcp_server", ("mcpServers", "servers"))):
                for key in keys:
                    if isinstance(data.get(key), dict):
                        for name in data[key]:
                            self.add(kind, name, scope, path, "unknown")

    def duplicates(self):
        return [
            {"name": name, "paths": [label for label, _ in found],
             "identical": len({digest for _, digest in found}) == 1}
            for name, found in sorted(self._skill_hashes.items()) if len(found) > 1
        ]

    def totals(self):
        totals = {}
        for state in STATES:
            matches = [i for i in self.items if i["state"] == state]
            chars = sum(i["loaded_chars"] for i in matches)
            totals[state] = {"count": len(matches), "loaded_chars": chars,
                             "est_tokens": round(chars / CHARS_PER_TOKEN)}
        return totals


def fixed(state):
    """Classifier for files whose state does not depend on their header."""
    def classify(_fields, size):
        return state, size if state in ("always", "conditional", "unknown") else 0
    return classify


def paths_state(fields, size):
    return ("conditional" if "paths" in fields else "always"), size


def apply_to_state(fields, size):
    pattern = fields.get("applyTo", "")
    if not pattern:
        return "on_demand", 0
    everything = any(part.strip() in ("*", "**", "**/*")
                     for part in pattern.split(","))
    return ("always" if everything else "conditional"), size


def trigger_state(fields, size):
    trigger = fields.get("trigger", "")
    if trigger == "always_on":
        return "always", size
    if trigger == "model_decision" and fields.get("description"):
        return "always", len(fields["description"])
    if trigger == "glob" and (fields.get("globs") or fields.get("glob")):
        return "conditional", size
    if trigger == "manual":
        return "on_demand", 0
    return "not_loaded", 0


def audit(tool, repo, home):
    run = Audit(tool, repo, home)
    run.scan_skills()
    run.scan_agents()
    run.scan_instructions()
    run.scan_hooks_and_servers()
    return {
        "tool": tool,
        "chars_per_token_estimate": CHARS_PER_TOKEN,
        "totals": run.totals(),
        "items": run.items,
        "duplicates": run.duplicates(),
        "warnings": sorted(set(run.warnings)),
        "not_measured": NOT_MEASURED + NOT_MEASURED_BY_TOOL[tool],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tool", required=True, choices=TOOLS)
    parser.add_argument("--repo", default=".", help="repository root (default: .)")
    parser.add_argument("--home", default=str(Path.home()), help="user profile folder")
    args = parser.parse_args(argv)
    repo, home = Path(args.repo).resolve(), Path(args.home).resolve()
    for folder in (repo, home):
        if not folder.is_dir():
            parser.error(f"not a folder: {folder}")
    json.dump(audit(args.tool, repo, home), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
