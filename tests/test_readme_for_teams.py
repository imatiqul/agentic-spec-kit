"""The README for teams (RFT-1 to RFT-5, docs/design/readme-for-teams.md).

Each test is named after the acceptance criterion it proves. They read the README, and the documents and files that its
new lines name; nothing is run. How GitHub shows the page is not seen here: a link to a heading is held to the anchor
that GitHub's rule gives the heading, as `anchor` below writes that rule down.
Run: python -m pytest tests/test_readme_for_teams.py -q
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

PARTS = ["Release 0.7.1, published on 2026-12-16", "Between the two releases",
         "Release 0.7.0, published on 2026-12-13: the first release", "Not seen yet, as of 2026-12-16"]


def flat(s: str) -> str:
    return " ".join(s.split())


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def headings(md: str) -> list[tuple[int, str, int]]:
    """Each heading as (level, text, line index), leaving out lines inside fenced code blocks."""
    found, fence = [], None
    for i, line in enumerate(md.splitlines()):
        stripped = line.strip()
        if fence is None:
            opening = re.match(r" {0,3}(`{3,}|~{3,})", line)
            if opening:
                fence = opening.group(1)
                continue
            heading = re.match(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$", line)
            if heading:
                found.append((len(heading.group(1)), heading.group(2) or "", i))
        elif stripped.startswith(fence[0] * len(fence)) and not stripped.strip(fence[0]):
            fence = None
    return found


def anchor(heading: str) -> str:
    """GitHub's anchor for a heading: its text as shown, in lower case, without each character that is not a letter, a
    digit, a space, a hyphen or an underscore, and each space written as a hyphen."""
    shown = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    parts = re.split(r"(`[^`]*`)", shown)
    shown = "".join(p.strip("`") if p.startswith("`") else p.replace("**", "").replace("*", "") for p in parts)
    return "".join(c for c in shown.lower() if c.isalnum() or c in " -_").replace(" ", "-")


def anchors(md: str) -> set[str]:
    seen: dict[str, int] = {}
    out = set()
    for _, text, _ in headings(md):
        base = anchor(text)
        n = seen.get(base, 0)
        out.add(base if n == 0 else f"{base}-{n}")
        seen[base] = n + 1
    return out


def section(md: str, title: str) -> str:
    """The text under a heading, up to the next heading of the same level or higher."""
    lines, marks = md.splitlines(), headings(md)
    for k, (level, text, i) in enumerate(marks):
        if text == title:
            end = next((j for lv, _, j in marks[k + 1:] if lv <= level), len(lines))
            return "\n".join(lines[i + 1:end])
    raise AssertionError(f"no heading {title!r}")


def links(md: str) -> list[str]:
    return re.findall(r"\[[^\]]*\]\(([^)\s]+)\)", md)


def unreached(md: str, page: Path, root: Path) -> list[str]:
    """The links in `md`, written on `page`, that name no file under `root`, or no heading of the file they name."""
    bad = []
    for target in links(md):
        if re.match(r"[a-z][a-z0-9+.-]*:", target):
            continue
        path, _, fragment = target.partition("#")
        file = (page.parent / path).resolve() if path else page.resolve()
        if root.resolve() not in file.parents or not file.is_file():
            bad.append(target)
        elif fragment and fragment not in anchors(file.read_text(encoding="utf-8")):
            bad.append(target)
    return bad


def status_block(md: str) -> str:
    lines = md.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(">"))
    end = next((i for i in range(start, len(lines)) if not lines[i].startswith(">")), len(lines))
    return "\n".join(lines[start:end])


def new_rows(md: str) -> list[str]:
    return [line for line in section(md, "Start here").splitlines()
            if line.startswith("| See what changed lately") or line.startswith("| Make sure the path guard is on")]


# ── RFT-1: the status block ──

STATUS = [
    "> **Status: pre-alpha, public. Newest release: 0.7.1, published on 2026-12-16.**",
    "The kit installs by name with Spec Kit's own commands.",
    "It has 109 checks, each with a passing and a failing fixture, and its tests run on Linux, Windows and macOS.",
    "Since 2026-11-27 it has run on one project's live GitHub repository, the reference project's: its pipeline runs there, "
    "and two gates of a spec were approved there in a pull-request review.",
    "Not seen yet: a coding agent's runtime running the path guard, a gate approved by a reviewer who did not also write the "
    "change, and a tracker other than GitHub, or a chat or mail service, reached by the kit live.",
    "Do not rely on it for real work.",
    "> [What's new](#whats-new) has the recent changes and what they mean for a team.",
    "[Status in detail](#status-in-detail) has the particulars.",
    "[`docs/limits.md`](docs/limits.md) lists what the kit does not do.",
]


def test_AC_001_the_status_block_says_where_the_kit_stands_today_with_its_dates():
    block = flat(status_block(read("README.md")))
    missing = [s for s in STATUS if flat(s) not in block]
    assert not missing, missing
    for stale in ("107 checks", "never been run against a live GitHub repository", "has been used once on real work"):
        assert stale not in block, stale


# ── RFT-2: what is new, before "Start here" ──

WHATS_NEW_OPENING = [
    "Newest first, for a team that is deciding whether and how to use the kit. Each point names the document that has the "
    "details. [`docs/release-notes.md`](docs/release-notes.md) has every change as it was made, with its date.",
]

RELEASE_071 = [
    "**For a team that works with GitHub Copilot or Claude Code.** The path guard is a command that the coding agent's runtime "
    "runs before each tool call. It blocks a file write outside the work in progress, and it judges file-writing tools only: a "
    "file that a shell command writes is caught at hand-off and in CI, after it was made. Release 0.7.1 changes the guard in "
    "four ways.",
    "- **Copilot's agents are held to their own paths.** The guard reads the agent's name where GitHub Copilot gives it, under "
    "`agentType`, as well as under Claude Code's `agent_type`. And where the guard itself fails, for one on a `kit.yml` that "
    "cannot be read, it blocks Copilot's write as it blocks Claude Code's. Release 0.7.0 did neither.",
    "- **A call behind a byte order mark is judged.** Where the console's input code page is UTF-8, Windows PowerShell 5.1 puts "
    "the bytes `EF BB BF` in front of what it pipes to a program; a run on GitHub's Windows runner showed it on 2026-12-15. "
    "Behind them release 0.7.0's guard judged an empty call and let the write through. Release 0.7.1's reads the call as UTF-8, "
    "with or without the mark.",
    "- **The guard finds a Python with PyYAML.** Where the Python that the hook starts has none, the guard starts itself once "
    "more with the project's own `.venv`, if the project has one.",
    "- **`agentic.py doctor` says whether the guard is on,** for each coding agent the project is set up for: whether a hook "
    "names the guard, which Python the hook starts, and whether that Python has PyYAML. On Windows it asks the Python that a "
    "shell finds on the path. It reports, and does not fail for it.",
    "A call that is no JSON still passes the guard unjudged, and nothing says so ([`docs/limits.md`](docs/limits.md)).",
    "**For a team that publishes bundles or lists them.** Each bundle's archive is in the release under upstream's file name "
    "as well, `agentic-<profile>-0.7.1.zip`, with the same bytes. Each bundle's README says who the bundle is for, how to "
    "install it and how to start.",
    "**To move a project from release 0.7.0:**",
    "- Installed by name: `specify bundle update agentic-<profile>`, then `agentic.py doctor` "
    "([`docs/upgrade.md`](docs/upgrade.md#from-a-release-by-name)). Where the project has the MCP server, "
    "`specify extension update agentic-mcp` as well: no bundle brings it, and Spec Kit asks before it updates.",
    "- Within an hour of a release, or of the project's last look at the catalogs, the update can stop with 1, since Spec Kit "
    "keeps each catalog it has read for an hour. Remove the four cache folders that the upgrade guide names, and run it again.",
    "- Installed with the script: run the script again ([`docs/upgrade.md`](docs/upgrade.md#the-steps)).",
    "- Either way the update leaves the hook as it was, and what the project wrote.",
    "**On Windows,** where PowerShell starts the hook with `-Command`, the guard's refusal, exit code 2, comes back as 1. By "
    "GitHub's reference Copilot refuses the write for a 1 as well. In VS Code that holds for a session in the Copilot harness; "
    "the Local harness, which VS Code calls deprecated, only warns, and the write goes ahead. The hook's command is Spec Kit's "
    "([`docs/limits.md`](docs/limits.md)).",
    "**What ran.** When the release was published, the release check installed each bundle by its name from GitHub on Linux, "
    "Windows and macOS, each with Spec Kit 1.4.3 and with 1.5.0, held every installed file to the tag's and removed the bundle "
    "again. Six projects that had installed release 0.7.0 by name were updated to release 0.7.1 against GitHub, on Linux.",
]

BETWEEN = [
    "These are in the repository, and not in a release:",
    "- **[`docs/remove.md`](docs/remove.md)** says how to take the kit out of a project again, and what stays.",
    "- **[`docs/install.md`](docs/install.md#install-by-name)** has, after the bundle's line, the two lines that wire the path "
    "guard into the coding agent's settings: `specify extension disable agentic-team`, then `specify extension enable "
    "agentic-team`. A bundle's install leaves that out, and does not say so. [Section 3](docs/install.md#3-check) of the guide "
    "has a line, for bash and for PowerShell, that shows whether the guard is on.",
    "- **`scripts/check_release.py`** tries a published release where it is published: for each profile a new project, the "
    "install guide's catalog lines as they are written, the bundle by its name, every installed file held to the tag's, and "
    "the removal. The workflow `release-check.yml` runs it on Linux, Windows and macOS when a release is published, and when "
    "a person starts it and names the newest release's tag.",
]

RELEASE_070 = [
    "- **The kit installs by its name.** Add the kit's five catalogs to a project once, then run `specify bundle install "
    "agentic-lite`, `agentic-standard` or `agentic-regulated` ([`docs/install.md`](docs/install.md#install-by-name)). The kit "
    "is in none of upstream's community catalogs. A bundle installs what the install script installs for its profile, file "
    "for file, except that on Windows Spec Kit writes the three workflow files with Windows line ends. The install scripts "
    "still work.",
    "- **Adding the kit's catalogs takes Spec Kit's own out of the project's lists.** The install guide says how to add them "
    "again.",
    "- **A project can be held to one release:** in the catalog lines, `download/v<version>` where they say `latest/download`.",
    "- **Without a sign-in GitHub answers 60 requests an hour for one address,** which an office or a hosted runner may share, "
    "and a bundle's install takes up to 24. When a line stops with `rate limit exceeded`, nothing was installed, and the same "
    "line, run again, installs.",
    "- **Every part carries one version,** and `agentic.py --version` prints it.",
    "- **Each file is checked against the SHA-256 that its catalog gives,** and the release's `SHA256SUMS` lists the same "
    "checksums. Nothing is signed.",
]

NOT_SEEN = [
    "- A coding agent's runtime, Claude Code's or GitHub Copilot's, loading the rendered agent files or running the path "
    "guard. The guard's command has been run by hand and by the kit's tests.",
    "- A gate approved on GitHub by a reviewer who did not also write the change. On the reference repository one person "
    "holds every role.",
    "- Requirements read live from Jira, Azure DevOps or ClickUp, or a notification sent to Slack, Teams or by email. On "
    "GitHub, `connect fetch` has read a live issue and a Project.",
    "- The pipeline files for Azure Pipelines and GitLab CI, in those systems.",
    "- A person installing the kit on a Windows machine of their own, as far as the record shows.",
    "- An update by name against GitHub on Windows or on macOS.",
    "[`docs/limits.md`](docs/limits.md) has the full list, and each limit with its date.",
]


def test_AC_002_whats_new_is_the_first_section_and_start_here_the_next():
    md = read("README.md")
    level_two = [text for level, text, _ in headings(md) if level == 2]
    assert level_two[:2] == ["What's new", "Start here"], level_two[:3]
    first = next(i for level, _, i in headings(md) if level == 2)
    before = flat("\n".join(md.splitlines()[:first]))
    assert "An Agentic Specification-Driven Development toolkit that builds on" in before
    assert "who must approve." in before


def test_AC_002_its_four_parts_come_newest_first():
    whats_new = section(read("README.md"), "What's new")
    level_three = [text for level, text, _ in headings(whats_new) if level == 3]
    assert level_three == PARTS, level_three
    assert flat(WHATS_NEW_OPENING[0]) in flat(whats_new.split("### ")[0])


def test_AC_002_each_part_says_what_the_spec_asks_of_it():
    md = read("README.md")
    for title, held in zip(PARTS, (RELEASE_071, BETWEEN, RELEASE_070, NOT_SEEN)):
        part = flat(section(md, title))
        missing = [s for s in held if flat(s) not in part]
        assert not missing, (title, missing)


def test_AC_002_what_a_part_says_a_document_has_that_document_has():
    limits = flat(read("docs/limits.md"))
    assert "A call that is no JSON at all still passes unjudged, and nothing says so." in limits
    assert "Where PowerShell is started with `-Command`, a program's exit code other than 0 or 1 comes back as 1" in limits
    assert "Its Local harness, which it calls deprecated and to be removed by February 2027" in limits
    upgrade = section(read("docs/upgrade.md"), "From a release, by name")
    assert re.search(r"^specify extension update agentic-mcp\s", upgrade, flags=re.M), "no line updates the MCP server"
    for cache in (".specify/extensions/.cache", ".specify/presets/.cache", ".specify/workflows/.cache",
                  ".specify/workflows/steps/.cache"):
        assert cache in upgrade, cache
    by_name = section(read("docs/install.md"), "Install by name")
    assert len(re.findall(r"^specify [a-z ]*catalog add ", by_name, flags=re.M)) == 5
    assert "specify extension disable agentic-team" in by_name and "specify extension enable agentic-team" in by_name
    assert "`download/v<version>`" in by_name and "`latest/download`" in by_name
    check = section(read("docs/install.md"), "3. Check")
    assert "```bash" in check and "```powershell" in check and "speckit.agentic-team.guard" in check
    workflow = yaml.safe_load(read(".github/workflows/release-check.yml"))
    on = workflow.get("on", workflow.get(True))
    assert on["release"]["types"] == ["published"] and "tag" in on["workflow_dispatch"]["inputs"]
    assert (ROOT / "scripts" / "check_release.py").is_file() and (ROOT / "docs" / "remove.md").is_file()


# ── RFT-3: two rows in "Start here" ──

ROW_NEW = "| See what changed lately, and what it means for your team | [What's new](#whats-new) | |"
ROW_GUARD = ("| Make sure the path guard is on in a project | [`docs/install.md`](docs/install.md#3-check), section 3, and "
             "`agentic.py doctor` | `/speckit.agentic.doctor` |")


def test_AC_003_start_here_points_to_whats_new_and_to_the_guards_check():
    rows = [line for line in section(read("README.md"), "Start here").splitlines() if line.startswith("| ")]
    video = next(i for i, row in enumerate(rows) if row.startswith("| Watch it first"))
    assert rows[video + 1] == ROW_NEW, rows[video + 1]
    upgrade = next(i for i, row in enumerate(rows) if row.startswith("| Move a project to a newer kit"))
    assert rows[upgrade + 1] == ROW_GUARD, rows[upgrade + 1]
    command = read("extensions/agentic/commands/doctor.md")
    assert "agentic.py doctor" in command


# ── RFT-4: four sentences on live GitHub ──

NOW = [
    "And some of what the diagrams show has only been run with stand-ins, or once: pull requests on a live GitHub repository "
    "have been read only since 2026-11-27, on the reference repository, where one person holds every role, and no "
    "coding-agent runtime has loaded the agent files.",
    "Note over A,CI: Run on a live GitHub repository since 2026-11-27,<br/>with one person in every role there.",
    "- This path first ran on a live GitHub repository on 2026-11-27, on the reference repository: its owner, who holds every "
    "role there, approved two gates of a spec with the single-approver exception, and the pipeline passed the records "
    "([`docs/design/first-gate-on-github.md`](docs/design/first-gate-on-github.md)). A gate approved by a reviewer who did "
    "not also write the change has not been seen. The kit's tests use recorded GitHub responses and the file adapter, a file "
    "that stands in for GitHub in tests and proves nothing about who approved.",
    "Until 2026-11-27 nothing had been run against a live GitHub repository. Since then the kit's pipeline runs on the "
    "reference repository, and two gates of a spec were approved there that day "
    "([`docs/design/first-gate-on-github.md`](docs/design/first-gate-on-github.md)). No tracker but GitHub, and no chat or "
    "mail service, has been reached live.",
]
BEFORE = [
    "no pull request on a live GitHub repository has been read",
    "Not yet run on a live GitHub repository.",
    "This path has not been run against a live GitHub repository.",
    "Nothing has been run against a live GitHub repository or a live tracker or chat service yet.",
]


def test_AC_004_the_four_sentences_on_live_github_say_since_when():
    md = flat(read("README.md"))
    missing = [s for s in NOW if flat(s) not in md]
    assert not missing, missing
    left = [s for s in BEFORE if s in md]
    assert not left, left
    for sentence, where in zip(NOW, ("The kit in four diagrams", "What happens on a pull request",
                                      "What happens on a pull request", "Status in detail")):
        assert flat(sentence) in flat(section(read("README.md"), where)), where


# ── RFT-5: every link of the new lines reaches ──

def test_AC_005_every_link_of_the_new_lines_names_a_file_and_a_heading_that_are_there():
    md = read("README.md")
    new_lines = "\n".join([status_block(md), section(md, "What's new"), *new_rows(md)])
    assert len(links(new_lines)) == 15, links(new_lines)
    assert not unreached(new_lines, README, ROOT), unreached(new_lines, README, ROOT)


def test_AC_005_the_helper_names_a_link_to_a_file_or_a_heading_that_is_not_there(tmp_path):
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "guide.md").write_text("# Guide\n\n## 3. Check\n\n## What's new\n\n## What's new\n", encoding="utf-8")
    (tmp_path / "outside.md").write_text("# Outside\n", encoding="utf-8")
    page = root / "README.md"
    page.write_text("# Top\n\n## Start here\n\n```bash\n# Not a heading\n```\n", encoding="utf-8")
    broken = "[a](docs/missing.md) [b](docs/guide.md#no-such-heading) [c](#not-a-heading) [d](../outside.md)"
    assert unreached(broken, page, root) == ["docs/missing.md", "docs/guide.md#no-such-heading", "#not-a-heading",
                                             "../outside.md"]
    whole = ("[a](docs/guide.md) [b](docs/guide.md#3-check) [c](docs/guide.md#whats-new-1) [d](#start-here) "
             "[e](https://example.com/x#y)")
    assert unreached(whole, page, root) == []


def test_AC_005_the_anchor_is_githubs_for_the_headings_that_the_readme_links_to():
    assert anchor("What's new") == "whats-new"
    assert anchor("3. Check") == "3-check"
    assert anchor("From a release, by name") == "from-a-release-by-name"
    assert anchor("0.1 Govern — `extensions/agentic`") == "01-govern--extensionsagentic"
    assert anchor("Release 0.7.0, published on 2026-12-13: the first release") == \
        "release-070-published-on-2026-12-13-the-first-release"
