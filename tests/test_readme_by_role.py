"""A short README, with a path for each role (RBR-1 to RBR-11, docs/design/readme-by-role.md).

Each test is named after the acceptance criterion it proves. They read the README, the six documents its long sections
moved to, and the documents that name them. A link to a heading is held to the anchor that GitHub's rule gives the
heading, as `tests/test_readme_for_teams.py` writes that rule down. Two things are run: the kit's own `--help`, in a copy
of its extensions that has only the Lite profile's (RBR-9), and, where Spec Kit's `specify` is installed, the install of
the Lite profile into one project set up for Claude Code and one set up for GitHub Copilot (RBR-11).
Run: python -m pytest tests/test_readme_by_role.py -q
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_readme_for_teams import anchors, flat, headings, links, section  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

MOVED = {   # each document, and the sections of the README that moved to it, in this order
    "docs/whats-new.md": ["What's new"],
    "docs/guide/how-it-works.md": ["The kit in four diagrams", "How one change moves", "What happens on a pull request", "Who does what",
                                   "What you do, by role", "One change, seen whole", "What the kit refuses, and where it stops", "More diagrams"],
    "docs/guide/coding-agents.md": ["Use it with Claude Code or GitHub Copilot"],
    "docs/guide/first-day.md": ["Try it", "Your first day"],
    "docs/where-things-are.md": ["Where things are"],
    "docs/status.md": ["Status in detail", "Progress", "Release slices", "Working rules for this repository"],
}
SAID = {    # one sentence of each moved section, as the README had it
    "What's new": "Newest first, for a team that is deciding whether and how to use the kit.",
    "The kit in four diagrams": "The rest of this page explains the kit with four diagrams. Read them in order.",
    "How one change moves": "A change starts as a request and ends as a release.",
    "What happens on a pull request": "A gate is passed in one place only: a review on a pull request, written by a named person.",
    "Who does what": "Three kinds of actor take part in a change: agents that write, agents that review, and people.",
    "What you do, by role": "A role is a job at a gate.",
    "One change, seen whole": "The kit keeps everything about one change in the repository, in seven places.",
    "What the kit refuses, and where it stops": "Some things are refused on the spot by a command.",
    "More diagrams": "goes one level deeper, on three subjects:",
    "Use it with Claude Code or GitHub Copilot": "The kit reaches a coding agent in three ways.",
    "Try it": "The self-test takes under a minute.",
    "Your first day": "It is a deliberately small system: two services, a shared library, a shared database and an external API.",
    "Where things are": "The specification of the kit and the plan for building it.",
    "Status in detail": "All six slices (0.1 to 0.6) are built: 105 checks, each with a passing and a failing fixture.",
    "Progress": "Upstream and community audit",
    "Release slices": "Slices 0.5 and 0.6 were added at the owner's request on 2026-11-21 and are not yet in the charter.",
    "Working rules for this repository": "Agents never merge, mark a pull request ready, or approve.",
}
PATHS = ["Developers and software engineers", "QA engineers", "Engineering managers", "Solutions architects", "Product owners",
         "Teams that adopt the kit"]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def unreached(md: str, page: Path, root: Path = ROOT) -> list[str]:
    """The links in `md`, written on `page`, that name no file or folder under `root`, or no heading of the file they name."""
    bad = []
    for target in links(md):
        if re.match(r"[a-z][a-z0-9+.-]*:", target):
            continue
        path, _, fragment = target.partition("#")
        to = (page.parent / path).resolve() if path else page.resolve()
        inside = to == root.resolve() or root.resolve() in to.parents
        if not inside or not (to.is_file() or (to.is_dir() and not fragment)):
            bad.append(target)
        elif fragment and fragment not in anchors(to.read_text(encoding="utf-8")):
            bad.append(target)
    return bad


def prose_sentences(md: str) -> list[str]:
    """The sentences of a page's prose: what is not in a code block, a table or a heading, its link targets set aside."""
    lines, fence = [], None
    for line in md.splitlines():
        stripped = line.strip()
        if fence is None:
            opening = re.match(r"(`{3,}|~{3,})", stripped)
            if opening:
                fence = opening.group(1)
            elif stripped and not stripped.startswith(("|", "#")):
                lines.append(re.sub(r"^(?:> |[-*] |\d+\. )", "", stripped))
        elif stripped.startswith(fence[0] * len(fence)) and not stripped.strip(fence[0]):
            fence = None
    sentences = []
    for paragraph in lines:
        paragraph = re.sub(r"\]\([^)]*\)", "]", paragraph)
        sentences += [s for s in re.split(r"(?<=[.?!])\s+(?=[A-Z`*\[\"(])", paragraph) if s.strip()]
    return sentences


def blocks(md: str, title: str) -> list[list[str]]:
    """The lines of each code block in one section."""
    found, current = [], None
    for line in section(md, title).splitlines():
        if line.startswith("```"):
            if current is None:
                current = []
            else:
                found.append(current)
                current = None
        elif current is not None:
            current.append(line)
    return found


def gates_in(sentence: str) -> set[str]:
    return set(re.findall(r"\bG[0-7]\b", sentence))


# ── RBR-1: short, in short sentences ──

def test_AC_001_the_readme_is_short_and_no_sentence_of_its_prose_is_long():
    text = read("README.md")
    assert len(text.splitlines()) <= 200, f"the README has {len(text.splitlines())} lines"
    assert len(text.encode("utf-8")) <= 18000, f"the README has {len(text.encode('utf-8'))} bytes"
    sentences = prose_sentences(text)
    assert len(sentences) >= 80, len(sentences)
    long = [s for s in sentences if len(s.split()) > 40]
    assert not long, long


def test_AC_001_a_long_sentence_is_seen_and_code_and_tables_are_not_prose():
    page = ("# Title\n\nOne short sentence. " + "Word " * 41 + "ends here.\n\n```bash\n" + "code " * 60 + "\n```\n\n| a | b |\n|---|---|\n| "
            + "cell " * 60 + "|\n\n- A [link](docs/a.md#x) that counts its words.\n")
    sentences = prose_sentences(page)
    assert [len(s.split()) for s in sentences] == [3, 43, 6], [len(s.split()) for s in sentences]


# ── RBR-2: the status block ──

STATUS = [
    "> **Status: newest release 0.7.1, published on 2026-12-16.**",
    "It installs by name with Spec Kit's own commands, and its tests run on Linux, Windows and macOS.",
    "Since 2026-11-27 it has run on one project's live GitHub repository.",
    "Not seen yet: a coding agent's runtime running the path guard, and a gate approved by a reviewer who did not also write the change.",
    "> [What's new](docs/whats-new.md) · [Status in detail](docs/status.md) · [Limits](docs/limits.md)",
]


def test_AC_002_the_status_block_says_where_the_kit_stands_with_its_dates():
    lines = read("README.md").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(">"))
    end = next(i for i in range(start, len(lines)) if not lines[i].startswith(">"))
    block = flat("\n".join(lines[start:end]))
    missing = [s for s in STATUS if flat(s) not in block]
    assert not missing, missing
    assert start == 2 and lines[0] == "# agentic-spec-kit", "the status block comes first, under the title"
    for gone in ("pre-alpha", "for real work"):   # the owner took both labels away on 2026-12-16
        assert gone not in block.lower(), gone


# ── RBR-3: try it, and install it ──

def test_AC_003_the_install_lines_are_the_install_guides_and_end_with_doctor():
    readme = read("README.md")
    install, = blocks(readme, "Put it on your project")
    guide = blocks(read("docs/install.md"), "Install by name")[0]
    ours = [line for line in install if line.startswith("specify ")]
    last = next(i for i, line in enumerate(guide) if line.startswith("specify extension enable agentic-team"))
    assert ours == guide[:last + 1], "the README's install lines are the install guide's, in its order, up to the guard's two lines"
    assert install[-1] == "python .specify/extensions/agentic/scripts/agentic.py doctor"
    needs = flat(section(readme, "Put it on your project"))
    assert "You need Spec Kit 1.4.3 or later, Python 3.10 or later with PyYAML, and git." in needs
    assert "Needs: Spec Kit 1.4.3 or later" in read("docs/install.md") and "Python 3.10 or later with PyYAML" in read("docs/install.md")


def test_AC_003_the_try_lines_run_the_self_test_and_the_demo_in_a_clone():
    readme = read("README.md")
    trying, = blocks(readme, "Try it in five minutes")
    calls = [line.split("#")[0].strip() for line in trying]
    assert calls == ["python3 -m venv .venv", ". .venv/bin/activate", "pip install pyyaml",
                     "python extensions/agentic/scripts/agentic.py selftest", "python extensions/agentic/scripts/agentic.py demo"], calls
    assert "No project needed. In a clone of this repository:" in flat(section(readme, "Try it in five minutes"))


# ── RBR-4: a path for each role ──

def test_AC_004_find_your_path_has_the_six_paths_in_order_each_linked():
    readme = read("README.md")
    part = section(readme, "Find your path")
    assert [text for level, text, _ in headings(part) if level == 3] == PATHS
    rows = [line for line in part.splitlines() if line.startswith("| ") and "](#" in line]
    assert [re.search(r"\(#([^)]+)\)", row).group(1) for row in rows] == [
        "developers-and-software-engineers", "qa-engineers", "engineering-managers", "solutions-architects", "product-owners",
        "teams-that-adopt-the-kit"]
    assert ("Below, `agentic.py` stands for `python .specify/extensions/agentic/scripts/agentic.py`, run in your project." in flat(part))


def test_AC_004_each_path_has_numbered_steps_a_command_and_what_to_read_next():
    readme = read("README.md")
    for title in PATHS:
        path = section(readme, title)
        steps = re.findall(r"^(\d+)\. ", path, flags=re.M)
        assert steps == [str(n) for n in range(1, len(steps) + 1)] and len(steps) >= 3, (title, steps)
        assert "`agentic.py " in path or "`/speckit-" in path, f"{title}: no command"
        read_next = re.findall(r"Read next: ([^\n]*)", path)
        assert len(read_next) == 1 and links(read_next[0]), f"{title}: nothing to read next"
        assert all(target.startswith("docs/") for target in links(read_next[0])), (title, read_next)


def test_AC_004_the_gates_of_each_role_are_the_role_guides():
    table = section(read("docs/guide/roles.md"), "Who approves what")
    guide: dict[str, set[str]] = {}
    for row in re.findall(r"^\| (G[0-7]) \|[^|]*\| ([^|]*)\|", table, flags=re.M):
        gate, roles = row
        for role in roles.split(","):
            role = role.strip()
            if role and not role.startswith("and the roles"):
                guide.setdefault(role, set()).add(gate)
    readme = read("README.md")
    said = {"QA": "QA engineers", "Engineering Manager": "Engineering managers", "Solutions Architect": "Solutions architects",
            "Product Owner": "Product owners"}
    for role, title in said.items():
        approve = next(s for s in prose_sentences(section(readme, title)) if s.startswith("You approve"))
        assert gates_in(approve) == guide[role] - {"G0"}, (role, approve, guide[role])
    others = flat(section(readme, "Teams that adopt the kit"))
    assert gates_in(re.search(r"DevOps and SRE approve [^.]*\.", others).group(0)) == guide["DevOps / SRE"]
    assert "Security and Compliance approve G0, the constitution, with the product owner and the solutions architect." in others
    assert guide["Security and Compliance"] == {"G0"}
    assert {role for role, gates in guide.items() if "G0" in gates} == {"Product Owner", "Solutions Architect", "Security and Compliance"}


# ── RBR-5: the rest of the README ──

def test_AC_005_the_readme_has_its_sections_in_order_and_keeps_the_rules_and_the_licence():
    readme = read("README.md")
    assert [text for level, text, _ in headings(readme) if level == 2] == [
        "How it works", "Try it in five minutes", "Put it on your project", "Find your path", "With Claude Code or GitHub Copilot",
        "What's new", "Before you rely on it", "Find your way", "Working on this repository", "Licence"]
    rules = flat(section(readme, "Working on this repository"))
    for words in ("Agents never merge, mark a pull request ready, or approve.", "No real personal or health data, and no secrets.",
                  "its pipeline installs it through 1.4.3 and 1.5.0"):
        assert words in rules, words
    assert flat(section(readme, "Licence")) == "MIT. See `LICENSE` and `NOTICE.md`."
    agents = flat(section(readme, "With Claude Code or GitHub Copilot"))
    assert "Neither tool has yet run the kit's commands in a project, loaded the agent files or run the path guard." in agents
    rely = flat(section(readme, "Before you rely on it"))
    for words in ("**Approvals count only where the repository enforces them.**", "**It records and checks. It does not certify.**",
                  "Nor has it reached Jira, Azure DevOps, ClickUp, Slack, Teams or email live."):
        assert words in rely, words
    new = flat(section(readme, "What's new"))
    assert "**Release 0.7.1, 2026-12-16.**" in new and "**Release 0.7.0, 2026-12-13.**" in new
    assert "To move from 0.7.0, run `specify bundle update agentic-<profile>`, then `doctor`." in new
    way = section(readme, "Find your way")
    assert {doc for doc in MOVED if doc != "docs/whats-new.md"} <= set(links(way)), "the map names each document the README's sections moved to"


# ── RBR-6: the long sections moved, word for word ──

def test_AC_006_each_moved_section_is_a_heading_of_its_document_in_order_and_none_of_the_readme():
    readme_heads = {text for _, text, _ in headings(read("README.md"))}
    for doc, titles in MOVED.items():
        text = read(doc)
        heads = [h for _, h, _ in headings(text) if h in titles]
        assert heads == titles, (doc, heads)
        assert not (set(titles) - {"What's new"}) & readme_heads, (doc, set(titles) & readme_heads)
        head = flat("\n".join(text.splitlines()[:4]))
        assert "Until 2026-12-16 this was part of the [README](" in head, doc


def test_AC_006_a_sentence_of_each_moved_section_stands_in_its_new_document():
    for doc, titles in MOVED.items():
        text = read(doc)
        for title in titles:
            assert flat(SAID[title]) in flat(section(text, title)), (doc, title)


def test_AC_006_the_start_here_table_is_gone_and_whats_new_is_short_in_the_readme():
    readme = read("README.md")
    short = section(readme, "What's new")
    assert len(short.splitlines()) <= 8 and flat(SAID["What's new"]) not in flat(readme), "the README keeps What's new short"
    assert "### " not in short
    assert "## Start here" not in readme and "| You want to | Read | Or ask Claude Code or GitHub Copilot |" not in readme


# ── RBR-7: what named a moved section names its new place ──

def test_AC_007_the_guides_and_the_skill_name_the_new_places():
    workflow, install = flat(read("docs/guide/workflow.md")), flat(read("docs/install.md"))
    skill = flat(read(".claude/skills/agentic-spec-kit-try/SKILL.md"))
    assert "[How it works](how-it-works.md) shows how one change moves" in workflow and "Until 2026-12-16 both were part of the README." in workflow
    assert "| How one change moves | `how-it-works.md` |" in workflow and "| Your first day | `first-day.md` |" in workflow
    assert "The README shows how one change moves" not in workflow and "| README |" not in workflow
    assert "[`docs/guide/how-it-works.md`](guide/how-it-works.md#one-change-seen-whole)" in install
    assert 'are in the README under "One change, seen whole"' not in install
    assert "`docs/guide/first-day.md`, under \"Your first day\"" in skill and "The README's section \"Your first day\"" not in skill
    teams = flat(read("docs/design/readme-for-teams.md"))
    assert "RFT-1 and RFT-3 are replaced by RBR-2 and RBR-4 of `docs/design/readme-by-role.md`" in teams
    pages = ["README.md", *MOVED, *(str(p.relative_to(ROOT)) for p in sorted((ROOT / "docs" / "guide").glob("*.md"))),
             *(str(p.relative_to(ROOT)) for p in sorted((ROOT / ".claude" / "skills").glob("*/SKILL.md")))]
    for rel in pages:   # the owner took both labels away on 2026-12-16
        for gone in ("pre-alpha", "for real work"):
            assert gone not in read(rel).lower(), (rel, gone)
    assert "what has not been seen yet" in flat(read(".claude/skills/agentic-spec-kit-try/SKILL.md"))
    assert "some of what the kit does has not been seen on a real project yet" in flat(read(".claude/skills/agentic-spec-kit-install/SKILL.md"))


# ── RBR-8: every link reaches ──

def test_AC_008_every_link_of_the_readme_and_of_the_six_documents_reaches():
    for rel in ["README.md", *MOVED]:
        page = ROOT / rel
        text = page.read_text(encoding="utf-8")
        assert links(text), rel
        assert not unreached(text, page), (rel, unreached(text, page))


def test_AC_008_a_link_to_a_folder_reaches_and_one_that_is_not_there_does_not(tmp_path):
    root = tmp_path / "repo"
    (root / "docs" / "guide").mkdir(parents=True)
    (root / "docs" / "guide" / "a.md").write_text("# A\n\n## Words used here\n", encoding="utf-8")
    page = root / "docs" / "guide" / "b.md"
    page.write_text("# B\n", encoding="utf-8")
    assert unreached("[x](a.md#words-used-here) [y](../) [z](../../docs/guide/)", page, root) == []
    assert unreached("[x](a.md#no-such) [y](../nowhere/) [z](../#a-folder-has-no-headings) [w](../../../)", page, root) == [
        "a.md#no-such", "../nowhere/", "../#a-folder-has-no-headings", "../../../"]


# ── RBR-9: each path names its skills, in Claude Code or GitHub Copilot ──

AGENT_LINE = "**In Claude Code or GitHub Copilot:**"
SKILL = re.compile(r"`/([a-z][a-z0-9-]*)`")   # a skill as a person types it in either tool: a slash and its name, with hyphens
SPEC_KITS_OWN = {   # Spec Kit's own commands, as 1.4.3 and 1.5.0 install them as skills for both tools, seen on 2026-12-17
    "speckit-analyze", "speckit-checklist", "speckit-clarify", "speckit-constitution", "speckit-converge", "speckit-implement",
    "speckit-plan", "speckit-specify", "speckit-tasks"}
BOTH = "Standard and Regulated"
LITE = [part["id"] for part in yaml.safe_load(read("bundles/lite/bundle.yml"))["provides"]["extensions"]]


def kit_skills() -> dict[str, str]:
    """Each command of the kit's extensions under the name Spec Kit gives its skill, dots made hyphens, with its extension."""
    found = {}
    for manifest in sorted(ROOT.glob("extensions/*/extension.yml")):
        provides = yaml.safe_load(manifest.read_text(encoding="utf-8")).get("provides") or {}
        for command in provides.get("commands") or []:
            found[command["name"].replace(".", "-")] = manifest.parent.name
    return found


def repository_skills() -> set[str]:
    """The skills in this repository's `.claude/skills/`, which a person uses in a clone of it."""
    return {p.parent.name for p in ROOT.glob(".claude/skills/*/SKILL.md")}


def units(md: str) -> list[str]:
    """Where the rule of profiles applies: each numbered step whole, and each sentence of the other prose."""
    found, fence = [], None
    for line in md.splitlines():
        stripped = line.strip()
        if fence is None:
            opening = re.match(r"(`{3,}|~{3,})", stripped)
            if opening:
                fence = opening.group(1)
            elif re.match(r"\d+\. ", stripped):
                found.append(stripped)
            elif stripped and not stripped.startswith(("|", "#")):
                found += prose_sentences(stripped)
        elif stripped.startswith(fence[0] * len(fence)) and not stripped.strip(fence[0]):
            fence = None
    return found


def lite_commands(where: Path) -> set[str]:
    """The commands `agentic.py` has where the Lite profile's extensions are installed and no others, as its usage lists them."""
    extensions = where / "extensions"
    for part in LITE:
        shutil.copytree(ROOT / "extensions" / part, extensions / part, ignore=shutil.ignore_patterns("__pycache__"))
    done = subprocess.run([sys.executable, str(extensions / "agentic" / "scripts" / "agentic.py"), "--help"], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert done.returncode == 0, done.stdout + done.stderr
    return set(re.search(r"\{([a-z,-]+)\}", done.stdout).group(1).split(","))


def test_AC_009_each_path_has_one_line_for_both_coding_agents_first_under_its_first_line():
    readme = read("README.md")
    for title in PATHS:
        lines = [line for line in section(readme, title).splitlines() if line.strip() and not line.startswith("#")]
        ours = [line for line in lines if line.startswith(AGENT_LINE)]
        assert len(ours) == 1 and lines[1] == ours[0], f"{title}: one line for the coding agents, the first under the first line"
        assert len(set(SKILL.findall(ours[0]))) >= 2, f"{title}: the line names fewer than two skills"
    above = flat(section(readme, "Find your path").split("\n### ")[0])
    for words in ("Each path names the skills for its steps in Claude Code or GitHub Copilot.",
                  "Both tools get the same skills, by the same names: type `/` and the skill's name, or ask in plain words.",
                  "Not sure what comes next? Type `/speckit-agentic-guide`, or run `agentic.py report gates`."):
        assert words in above, words


def test_AC_009_each_skill_the_readme_names_is_one_the_install_or_this_repository_gives():
    named = set(SKILL.findall(read("README.md")))
    known = set(kit_skills()) | SPEC_KITS_OWN | repository_skills()
    assert len(named) >= 15, sorted(named)
    assert named <= known, sorted(named - known)
    assert repository_skills() == {"agentic-spec-kit-try", "agentic-spec-kit-install", "agentic-spec-kit-review"}


def test_AC_009_what_a_lite_project_does_not_have_is_named_with_standard_and_regulated(tmp_path):
    lite = lite_commands(tmp_path)
    assert {"check", "doctor", "gate", "report", "changeset", "work", "team"} <= lite and not {"impact", "map", "product"} & lite, sorted(lite)
    skills = {skill for skill, part in kit_skills().items() if part in LITE} | SPEC_KITS_OWN | repository_skills()
    needs, missing = 0, []
    for unit in units(read("README.md")):
        beyond = ([s for s in SKILL.findall(unit) if s not in skills]
                  + [c for c in re.findall(r"`agentic\.py ([a-z][a-z-]*)", unit) if c not in lite])
        if beyond:
            needs += 1
            if BOTH not in unit:
                missing.append((beyond, unit))
    assert not missing, missing
    assert needs >= 5, needs   # the paths do name what only Standard and Regulated have


def test_AC_009_the_rule_of_profiles_reads_a_step_whole_and_other_prose_by_its_sentences():
    page = ("Intro. At Standard and Regulated, `/a-b` does one thing. `/c-d` does another.\n\n"
            "```bash\nagentic.py impact\n```\n\n| `/e-f` | cell |\n\n"
            "1. At Standard and Regulated, see it. Then run `agentic.py impact --spec <spec>`.\n2. Run `agentic.py check`.\n")
    assert units(page) == ["Intro.", "At Standard and Regulated, `/a-b` does one thing.", "`/c-d` does another.",
                           "1. At Standard and Regulated, see it. Then run `agentic.py impact --spec <spec>`.", "2. Run `agentic.py check`."]


# ── RBR-10: where each tool finds the skills, and the one name with dots ──

def test_AC_010_the_readme_says_where_each_tool_finds_the_skills_and_writes_none_with_dots_but_one():
    readme = read("README.md")
    setup = flat(section(readme, "Put it on your project"))
    assert ("First set the project up for your coding agent: `specify init --integration claude` for Claude Code, "
            "or `--integration copilot` for GitHub Copilot.") in setup
    assert "specify init my-project --integration claude    # or copilot" in read("docs/install.md")
    agents = flat(section(readme, "With Claude Code or GitHub Copilot"))
    for words in ("the install puts the skills in `.claude/skills/` for Claude Code and in `.github/skills/` for GitHub Copilot, "
                  "under the same names.",
                  "Documents write a command with dots, as `/speckit.agentic.guide`: that is the skill `/speckit-agentic-guide`.",
                  "Neither tool has yet run the kit's commands in a project, loaded the agent files or run the path guard."):
        assert words in agents, words
    assert re.findall(r"`/speckit\.[^`]*`", readme) == ["`/speckit.agentic.guide`"], "the README names no other command with dots"
    guide = flat(read("docs/guide/coding-agents.md"))
    assert "`.claude/skills/` for Claude Code, `.github/skills/` for GitHub Copilot" in guide
    assert "`/speckit.agentic.guide` is the skill `speckit-agentic-guide`" in guide


# ── RBR-11: the same skills for both tools, from a real install ──

@pytest.fixture(scope="module")
def lite_projects(tmp_path_factory):
    """One project set up for Claude Code and one for GitHub Copilot, each with the Lite profile, by the kit's install script."""
    if shutil.which("specify") is None:
        pytest.skip("Spec Kit's `specify` program is not installed, so no project can be set up")
    from test_install_walk import installers, run, said
    found = installers()
    if not found:
        pytest.skip("no shell here runs the kit's install script")
    _, before, after = found[0]
    base = tmp_path_factory.mktemp("both-tools")
    made = {}
    for integration in ("claude", "copilot"):
        done = run(["specify", "init", f"shop-{integration}", "--integration", integration, "--non-interactive", "--ignore-agent-tools"], base)
        assert done.returncode == 0, said(done)
        made[integration] = base / f"shop-{integration}"
        done = run([*before, made[integration], *after], base)
        assert done.returncode == 0, said(done)
    return made


def skills_in(folder: Path) -> set[str]:
    return {p.parent.name for p in folder.glob("*/SKILL.md")}


def test_AC_011_the_install_gives_both_tools_the_same_skills_by_the_same_names(lite_projects):
    claude = skills_in(lite_projects["claude"] / ".claude" / "skills")
    copilot = skills_in(lite_projects["copilot"] / ".github" / "skills")
    kit = {name for name in claude if name.startswith("speckit-agentic")}
    assert kit == {name for name in copilot if name.startswith("speckit-agentic")}, sorted(claude ^ copilot)
    assert kit == {skill for skill, part in kit_skills().items() if part in LITE}, "what the README's rule takes a Lite project to have"
    assert SPEC_KITS_OWN <= claude and SPEC_KITS_OWN <= copilot, sorted(SPEC_KITS_OWN - (claude & copilot))


def test_AC_011_each_skill_the_readme_names_for_a_lite_project_is_one_it_has(lite_projects):
    claude = skills_in(lite_projects["claude"] / ".claude" / "skills")
    named = {skill for unit in units(read("README.md")) if BOTH not in unit for skill in SKILL.findall(unit)} - repository_skills()
    assert len(named) >= 8 and named <= claude, sorted(named - claude)
