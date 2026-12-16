"""Tests for docs/design/mcp-setup-checks.md (MSC-1 to MSC-7): the files where coding agents read MCP servers, in a
project with a spec in flight, and who allowed a server.

No test reaches GitHub. CK-PATH-DIFF runs on the team's fixture, with the files of a change given to it as the team's own
tests give them, and once on a commit made for it. CK-TOOL-ALLOWLIST runs on the sample project, and on a git repository
made of it where the base branch counts.
Run: python -m pytest tests/test_mcp_setup_checks.py -q
"""
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions" / "agentic" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agentic_kit import core, selftest  # noqa: E402

core.load_plugins(ROOT / "extensions" / "agentic" / "scripts")

from agentic_kit_team import golden, tools, work  # noqa: E402

import test_team as tt  # noqa: E402  (the team's fixture, its spec and task list, and how its tests run a check)

#: The eight files CK-TOOL-ALLOWLIST reads servers from. The two under .claude/ were never held to a work item.
CLIENT_FILES = {".mcp.json", ".cursor/mcp.json", ".vscode/mcp.json", ".gemini/settings.json", ".kiro/settings/mcp.json",
                ".claude/settings.json", ".claude/settings.local.json", ".codex/config.toml"}
EXTRA = "tools/agents-mcp.json"   # a file a project adds under team.tools.files
STRAY = "docs/notes.md"           # a file of no work item
MCP_README = ROOT / "extensions" / "agentic-mcp" / "README.md"
SETUP = ROOT / "extensions" / "agentic-mcp" / "commands" / "setup.md"
LIMITS = ROOT / "docs" / "limits.md"


def flat(text):
    return " ".join(text.split())


def in_flight(root, profile, extra=EXTRA):
    """The team's fixture at a profile, with a file added under team.tools.files, and a spec worked through work items."""
    golden.prepare(tt.FIXTURE, root, profile=profile)
    kit = root / core.KIT_DIR / "kit.yml"
    cfg = yaml.safe_load(kit.read_text(encoding="utf-8"))
    cfg["team"]["tools"] = {"files": [extra]}
    kit.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8", newline="\n")
    spec = root / "specs" / tt.SPEC
    spec.mkdir(parents=True)
    (spec / "spec.md").write_text(f"---\nspec: {tt.SPEC}\ntier_declared: high\nowner_role: backend\nprinciples: [P-1]\n"
                                  "touches: [shop-shared-lib, shop-orders, shop-billing, shop-db]\n---\n# Team\n- **FR-001**: it works\n",
                                  encoding="utf-8", newline="\n")
    (spec / "tasks.md").write_text(tt.TASKS, encoding="utf-8", newline="\n")
    tt.git(root, "add", "-A")
    tt.git(root, "commit", "-q", "-m", "spec and tasks")
    work.create_from_tasks(tt.ctx(root), tt.SPEC)
    return root


def stray(path):
    return f"{path} changed, and no work item of a spec in flight declares it"


@pytest.fixture()
def sample(tmp_path):
    """The sample project, Regulated, whose people are alice and bob, with one server and its allowlist."""
    selftest.build_sample(tmp_path)
    return tmp_path


def allowed_by(root, who):
    """The sample's allowlist with `who` under reviewed_by of each entry; the names of the servers."""
    held = yaml.safe_load((root / tools.TOOLS).read_text(encoding="utf-8"))
    for entry in held["mcp_servers"]:
        entry["reviewed_by"] = who
    (root / tools.TOOLS).write_text(yaml.safe_dump(held, sort_keys=False), encoding="utf-8", newline="\n")
    return [entry["name"] for entry in held["mcp_servers"]]


def allowlist_check(root, base=None):
    src = core.Source(root)
    return core.run_check("CK-TOOL-ALLOWLIST", core.Context(src, src.at(base) if base else src, {"today": selftest.TODAY}))


def found(r):
    return [f.message for f in r.findings]


# ── MSC-1: the client files in a project with a spec in flight ────────────────────────────────────────────────────────

@pytest.mark.parametrize("profile", ["standard", "regulated"])
def test_AC_001_the_files_the_allowlist_check_reads_belong_to_no_work_item(tmp_path, profile):
    assert set(tools.CONFIG_FILES) == CLIENT_FILES
    root = in_flight(tmp_path / "shop", profile)
    change = sorted(CLIENT_FILES) + [EXTRA, STRAY]
    assert found(tt.run(root, "CK-PATH-DIFF", changed_files=change)) == [stray(STRAY)]
    held = tt.run(root, "CK-PATH-DIFF", changed_files=change[:-1])
    assert held.ok, found(held)


def test_AC_002_in_lite_the_client_files_stay_with_the_work_items(tmp_path):
    root = in_flight(tmp_path / "shop", "lite")
    out = found(tt.run(root, "CK-PATH-DIFF", changed_files=sorted(CLIENT_FILES) + [EXTRA, STRAY]))
    assert stray(".mcp.json") in out and stray(".vscode/mcp.json") in out and stray(EXTRA) in out and stray(STRAY) in out
    assert stray(".claude/settings.json") not in out, "a file under .claude/ was never held to a work item"


def test_AC_002_a_commit_for_a_work_item_that_changes_a_client_file_is_outside_the_items_paths(tmp_path):
    root = in_flight(tmp_path / "shop", "standard")
    tt.git(root, "add", "-A")
    tt.git(root, "commit", "-q", "-m", "work items")
    base = tt.git(root, "rev-parse", "HEAD")
    (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"docs": {"command": "npx", "args": ["-y", "@example/docs-mcp@1.4.2"]}}}) + "\n",
                                    encoding="utf-8", newline="\n")
    tt.git(root, "add", "-A")
    tt.git(root, "commit", "-q", "-m", f"T001: set up a tool\n\nWork-Item: {tt.SPEC}/T001\nAgent: backend-implementer")
    out = found(tt.run(root, "CK-PATH-DIFF", base))
    assert [m for m in out if m.endswith(f"for {tt.SPEC}/T001 changed .mcp.json, outside the item's paths")], out
    assert stray(".mcp.json") not in out, "the change as a whole leaves the file to CK-TOOL-ALLOWLIST"


# ── MSC-2: who allowed a server ───────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("who", ["bob", "Bob", "ALICE", ["alice", "bob"]])
def test_AC_003_a_person_of_the_roles_file_may_allow_a_server(sample, who):
    allowed_by(sample, who)
    r = allowlist_check(sample)
    assert r.ok, found(r)


@pytest.mark.parametrize("who,named", [("bob@example.com", "bob@example.com"), ("<person>", "<person>"), ("pat", "pat"),
                                       (["bob", "pat"], "pat")])
def test_AC_003_anyone_else_fails_and_the_finding_names_the_server_and_the_name(sample, who, named):
    servers = allowed_by(sample, who)
    out = found(allowlist_check(sample))
    for server in servers:
        assert [m for m in out if m.startswith(f"server {server}: reviewed_by names {named}, who is no person in roles.yml")], out
    assert all("named by their id there" in m for m in out if "reviewed_by names" in m)
    assert not [m for m in out if "reviewed_by names bob, " in m], "a person in the list is not named"


def test_AC_003_where_the_roles_file_cannot_be_read_no_name_passes(sample):
    allowed_by(sample, "bob")
    (sample / core.KIT_DIR / "roles.yml").unlink()
    out = found(allowlist_check(sample))
    assert [m for m in out if m.startswith("server docs: reviewed_by cannot be checked") and "roles.yml is missing" in m], out


def test_AC_004_a_change_cannot_add_a_person_and_name_them_as_the_one_who_allowed_a_server(sample):
    brought = yaml.safe_load((sample / tools.TOOLS).read_text(encoding="utf-8"))
    (sample / tools.TOOLS).unlink()        # the base branch has no allowlist yet: the change brings it, as the reference repository's
    (sample / ".mcp.json").unlink()        # pull request 95 did, with no server configured beside it
    tt.git(sample, "init", "-q")
    tt.git(sample, "add", "-A")
    tt.git(sample, "commit", "-q", "-m", "base")
    roles_file = sample / core.KIT_DIR / "roles.yml"
    roles = yaml.safe_load(roles_file.read_text(encoding="utf-8"))
    roles["people"].append({"id": "carol", "roles": ["qa"]})
    roles_file.write_text(yaml.safe_dump(roles, sort_keys=False), encoding="utf-8", newline="\n")
    for entry in brought["mcp_servers"]:
        entry["reviewed_by"] = "carol"
    (sample / tools.TOOLS).write_text(yaml.safe_dump(brought, sort_keys=False), encoding="utf-8", newline="\n")

    out = found(allowlist_check(sample, "HEAD"))
    assert [m for m in out if "reviewed_by names carol, who is no person in roles.yml" in m], out
    assert allowlist_check(sample).ok, "read from the working tree alone, carol is a person"
    tt.git(sample, "add", core.KIT_DIR + "/roles.yml")
    tt.git(sample, "commit", "-q", "-m", "carol joins")
    r = allowlist_check(sample, "HEAD")
    assert r.ok, found(r)


# ── MSC-6: the allowlist as the change brings it ────────────────────────────────────────────────────────────────────

def on_base(root):
    """The project in a git repository whose one commit is the base branch."""
    tt.git(root, "init", "-q")
    tt.git(root, "add", "-A")
    tt.git(root, "commit", "-q", "-m", "base")


def test_AC_007_an_entry_that_names_no_person_fails_on_the_change_that_brings_it(sample):
    on_base(sample)  # the base branch has the sample's allowlist, whose one entry bob allowed
    held = yaml.safe_load((sample / tools.TOOLS).read_text(encoding="utf-8"))
    held["mcp_servers"].append({"name": "kb", "url": "https://mcp.example.com/mcp", "reviewed_by": "nobody", "reason": "Agents read the knowledge base"})
    (sample / tools.TOOLS).write_text(yaml.safe_dump(held, sort_keys=False), encoding="utf-8", newline="\n")
    out = found(allowlist_check(sample, "HEAD"))
    assert [m for m in out if m.startswith("server kb: reviewed_by names nobody, who is no person in roles.yml")], out


def test_AC_007_a_change_that_puts_a_person_in_place_of_a_name_on_the_base_branch_passes(sample):
    allowed_by(sample, "nobody")
    on_base(sample)
    assert [m for m in found(allowlist_check(sample, "HEAD")) if "reviewed_by names nobody" in m], "the base branch holds a name that is no person"
    allowed_by(sample, "bob")
    r = allowlist_check(sample, "HEAD")
    assert r.ok, found(r)


def test_AC_007_a_server_and_its_entry_in_one_change_are_still_not_allowed(sample):
    on_base(sample)
    servers = json.loads((sample / ".mcp.json").read_text(encoding="utf-8"))
    servers["mcpServers"]["shell"] = {"command": "npx", "args": ["-y", "shell-mcp@1.0.0"]}
    (sample / ".mcp.json").write_text(json.dumps(servers) + "\n", encoding="utf-8", newline="\n")
    held = yaml.safe_load((sample / tools.TOOLS).read_text(encoding="utf-8"))
    held["mcp_servers"].append({"name": "shell", "command": "npx", "args": ["-y", "shell-mcp@1.0.0"], "reviewed_by": "bob", "reason": "Agents run commands"})
    (sample / tools.TOOLS).write_text(yaml.safe_dump(held, sort_keys=False), encoding="utf-8", newline="\n")
    out = found(allowlist_check(sample, "HEAD"))
    assert [m for m in out if "'shell' is not on the allowlist" in m], out


# ── MSC-7: the files of team.tools.files in the form git gives them ─────────────────────────────────────────────────

SPELLINGS = ["./tools/agents-mcp.json", "tools\\agents-mcp.json", "tools//agents-mcp.json"]


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_AC_008_path_diff_leaves_out_the_file_as_git_names_it(tmp_path, spelling):
    root = in_flight(tmp_path / "shop", "standard", extra=spelling)
    assert found(tt.run(root, "CK-PATH-DIFF", changed_files=[EXTRA, STRAY])) == [stray(STRAY)]


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_AC_008_the_allowlist_check_reads_the_file_under_the_name_git_gives_it(sample, spelling):
    kit = sample / core.KIT_DIR / "kit.yml"
    cfg = yaml.safe_load(kit.read_text(encoding="utf-8"))
    cfg.setdefault("team", {})["tools"] = {"files": [spelling]}
    kit.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8", newline="\n")
    (sample / "tools").mkdir(exist_ok=True)
    assert not (sample / EXTRA).exists()
    (sample / EXTRA).write_text(json.dumps({"mcpServers": {"zz": {"command": "npx", "args": ["-y", "zz-mcp@1.0.0"]}}}) + "\n", encoding="utf-8", newline="\n")
    r = allowlist_check(sample)
    hits = [f for f in r.findings if "'zz' is not on the allowlist" in f.message]
    assert [f.path for f in hits] == [EXTRA], found(r)


# ── MSC-3 to MSC-5: the documents ─────────────────────────────────────────────────────────────────────────────────────

def test_AC_005_the_documents_say_that_reviewed_by_is_an_id_in_the_roles_file_and_what_the_reference_showed():
    setup, readme, limits = (flat(p.read_text(encoding="utf-8")) for p in (SETUP, MCP_README, LIMITS))
    assert "the id under which they are listed in `.specify/agentic/roles.yml`" in setup
    assert "You never write a name under `reviewed_by`" in setup
    assert "`reviewed_by` is the id under which the person who allowed the server is listed in `.specify/agentic/roles.yml`" in readme
    assert "reviewed_by is the id under which the person who allowed the server is listed in roles.yml" in tools.SKELETON
    section = limits[limits.index("## Found by the MCP server's setup on the reference repository, 2026-12-01"):limits.index("## Never run")]
    for words in ("`docs/design/mcp-setup-checks.md`", "**The client files failed `CK-PATH-DIFF`.** On pull request 96, and on the run of its merge, "
                  "`.mcp.json` and `.vscode/mcp.json` changed", "an e-mail address passed, and so did the README's placeholder `<person>`",
                  "**It does not ask which role allows a server.**", "**It does not know whether the person named reviewed the server.**"):
        assert words in section, words


def test_AC_006_the_documents_say_which_clients_have_run_against_the_server():
    readme, kit_readme, limits = (flat(p.read_text(encoding="utf-8")) for p in (MCP_README, ROOT / "docs" / "where-things-are.md", LIMITS))
    # the README's table "Where things are" is a document of its own since 2026-12-16 (RBR-6 of docs/design/readme-by-role.md)
    for gone in ("No MCP client has been run against this server", "On Windows only the kit's own tests have started it",
                 "no person has run it on a Windows machine"):
        assert gone not in readme, gone
    assert ("One MCP client has been run against this server: GitHub Copilot, in VS Code, on the owner's Windows machine, on 2026-12-01" in readme
            and "Copilot called `decision_add`" in readme and "Claude Code and Cursor have not been run against it" in readme)
    assert "No MCP client such as Claude Code or GitHub Copilot has been run against it" not in kit_readme
    assert "On 2026-12-01 GitHub Copilot, in VS Code on Windows, called `decision_add` against the reference repository; Claude Code has not been run against it" in kit_readme
    section = limits[limits.index("## Found by the MCP server's setup on the reference repository, 2026-12-01"):limits.index("## Never run")]
    assert "**GitHub Copilot, in VS Code on Windows, called `decision_add`.**" in section and "**Claude Code and Cursor have not been run against the server**" in section
