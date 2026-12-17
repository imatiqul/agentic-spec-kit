"""A short README, with a path for each role (RBR-1 to RBR-8, docs/design/readme-by-role.md).

Each test is named after the acceptance criterion it proves. They read the README, the six documents its long sections
moved to, and the documents that name them; nothing is run. A link to a heading is held to the anchor that GitHub's rule
gives the heading, as `tests/test_readme_for_teams.py` writes that rule down.
Run: python -m pytest tests/test_readme_by_role.py -q
"""
import re
import sys
from pathlib import Path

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
        assert "`agentic.py " in path or "`/speckit." in path, f"{title}: no command"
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
    assert "No coding agent's runtime has loaded the agent files or run the path guard." in agents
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
