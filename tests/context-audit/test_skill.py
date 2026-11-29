"""Format and citation checks for the skill's Markdown files."""

import re
from pathlib import Path

import pytest

import measure  # test_measure.py puts the scripts folder on the path
from test_measure import SCRIPTS

SKILL = SCRIPTS.parent
REFERENCES = {
    "claude": "claude-code.md",
    "copilot": "copilot.md",
    "antigravity": "antigravity.md",
}
TAG = re.compile(r"\[(D\d+(?:, D\d+)*|observed|unknown|script)\]")
LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")


def text_of(path):
    return path.read_text(encoding="utf-8")


def sections(text):
    """Map each `## heading` to its lines."""
    found, heading = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            found[heading] = []
        elif heading:
            found[heading].append(line)
    return found


def claims(lines):
    """Bullets (with continuation lines) and table data rows."""
    found, table_rows = [], 0
    for line in lines:
        table_rows = table_rows + 1 if line.startswith("|") else 0
        if table_rows > 2 or line.startswith("- "):
            found.append(line)
        elif found and line.startswith("  "):
            found[-1] += " " + line.strip()
    return found


def test_header_is_valid():
    fields = measure.frontmatter(text_of(SKILL / "SKILL.md"))
    assert fields["name"] == SKILL.name
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fields["name"])
    assert len(fields["name"]) <= 64
    # Kept short because a tool may list it despite the manual-only flag.
    assert 0 < len(fields["description"]) <= 200
    assert fields["disable-model-invocation"] == "true"


def test_skill_body_is_under_500_lines():
    assert len(text_of(SKILL / "SKILL.md").splitlines()) < 500


def test_skill_points_to_every_reference_and_the_script():
    body = text_of(SKILL / "SKILL.md")
    links = set(LINK.findall(body))
    assert {f"references/{name}" for name in REFERENCES.values()} <= links
    assert "scripts/measure.py" in body


def test_local_links_stay_in_the_skill_and_resolve():
    for page in SKILL.rglob("*.md"):
        prose = re.sub(r"`[^`\n]*`", "", text_of(page))
        for link in LINK.findall(prose):
            if link.startswith("http"):
                continue
            target = (page.parent / link).resolve()
            assert target.is_relative_to(SKILL.resolve()), (page.name, link)
            assert target.is_file(), (page.name, link)


@pytest.mark.parametrize("name", REFERENCES.values())
def test_every_claim_is_tagged_with_a_known_source(name):
    parts = sections(text_of(SKILL / "references" / name))
    sources = dict(
        re.findall(r"^- (D\d+): (https://\S+)", "\n".join(parts.pop("Sources")), re.M))
    assert sources
    cited = set()
    for heading, lines in parts.items():
        for line in lines:
            # Lines ending in ":" only introduce a list; other prose could hide a claim.
            assert (not line or line.startswith(("- ", "  ", "|"))
                    or line.endswith(":")), (heading, line)
        for claim in claims(lines):
            tags = TAG.findall(claim)
            assert tags, (heading, claim)
            for tag in tags:
                if tag.startswith("D"):
                    cited.update(tag.split(", "))
    assert cited == set(sources)


@pytest.mark.parametrize("name", REFERENCES.values())
def test_script_coverage_gaps_are_stated(name):
    parts = sections(text_of(SKILL / "references" / name))
    assert claims(parts["Script coverage gaps"])
