"""The MCP server's tool hints, as the specification defines them (HNT-1 to HNT-5, docs/design/mcp-tool-hints.md).

Each test is named after the acceptance criterion it proves. The server is started as a client starts it and spoken to
line by line, with the helpers of tests/test_mcp.py; the project is the one of tests/test_mcp_first_write.py, the
self-test's sample with one more spec, whose `kit.yml` names the file adapter.
Run: python -m pytest tests/test_mcp_tool_hints.py -q
"""
import re
from pathlib import Path

import yaml

import test_mcp as tm
import test_mcp_first_write as fw
from agentic_kit import core

ROOT = Path(__file__).resolve().parents[1]
KIT_YML = f"{core.KIT_DIR}/kit.yml"
REACHING = {"checks_run", "changeset_get"}  # the two tools that ask the enforcement adapter
TITLED = ("2026-07-28", "2025-11-25", "2025-06-18")


def listed(root, revision, write=False):
    """`tools/list` under one revision, from a server started as a client starts it."""
    with (fw.writing(root) if write else tm.server(root)) as client:
        if revision == "2026-07-28":
            tools = client.ask("tools/list", meta=tm.ENVELOPE)["result"]["tools"]
        else:
            client.open(revision)
            tools = client.ask("tools/list")["result"]["tools"]
        client.close()
    return tools


def with_adapter(root, adapter):
    """The project's `kit.yml` with another enforcement adapter, as a project on GitHub has it."""
    path = root / KIT_YML
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg["enforcement"] = {"adapter": adapter, "repository": "example/demo", "default_branch": "main"} if adapter == "github" else {"adapter": adapter, "default_branch": "main"}
    path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return root


def snapshot(root):
    return {name: (root / name).read_bytes() if (root / name).exists() else None for name in (fw.LOG, fw.AUDIT)}


# ── HNT-1: a title for people ───────────────────────────────────────────────────

def test_AC_001_each_tool_has_its_title_where_its_revision_has_one(tmp_path):
    root = fw.project(tmp_path / "project")
    for revision in TITLED + ("2025-03-26", "2024-11-05"):
        for tool in listed(root, revision, write=True):
            if revision in TITLED:
                assert isinstance(tool.get("title"), str) and tool["title"] and tool["title"] == tool["annotations"]["title"], (revision, tool["name"])
                assert list(tool)[:2] == ["name", "title"], (revision, tool["name"])
            elif revision == "2025-03-26":
                assert "title" not in tool and tool["annotations"]["title"], tool["name"]
            else:
                assert "title" not in tool and "annotations" not in tool, tool["name"]


# ── HNT-2, HNT-3: what a tool that reads says, and how far it reaches ───────────

def test_AC_002_a_tool_that_reads_says_so_and_its_world_is_as_wide_as_the_adapter(tmp_path):
    root = fw.project(tmp_path / "project")
    seen = {}
    for case in ("file", "github", "unreadable"):
        if case == "unreadable":
            (root / KIT_YML).write_text("enforcement: [this is not\n", encoding="utf-8")
        else:
            with_adapter(root, case)
        for revision in ("2026-07-28", "2025-03-26"):
            tools = [tool for tool in listed(root, revision) if tool["name"] != "decision_add"]
            assert tools and all(set(tool["annotations"]) == {"title", "readOnlyHint", "openWorldHint"} for tool in tools), (case, revision)
            assert all(tool["annotations"]["readOnlyHint"] is True for tool in tools), (case, revision)
            seen[case, revision] = {tool["name"] for tool in tools if tool["annotations"]["openWorldHint"]}
    names = {tool["name"] for tool in listed(root, "2026-07-28")}
    assert REACHING <= names, "this repository has the change page and the checks"
    for revision in ("2026-07-28", "2025-03-26"):
        assert seen["file", revision] == set(), revision
        assert seen["github", revision] == REACHING, revision
        assert seen["unreadable", revision] == REACHING, revision


# ── HNT-4: decision_add only adds ───────────────────────────────────────────────

def test_AC_003_decision_add_only_adds_and_refuses_a_log_it_would_rewrite(tmp_path):
    root = fw.project(tmp_path / "project")
    hints = {tool["name"]: tool["annotations"] for tool in listed(root, "2026-07-28", write=True)}
    assert hints["decision_add"] == {"title": "Add a question to a decision log", "readOnlyHint": False, "openWorldHint": False,
                                     "destructiveHint": False, "idempotentHint": True}
    first, second, third = fw.ASKED, "Is a note kept after its author leaves?", "Is a note shown to the author's manager?"
    with fw.writing(root) as client:
        client.open()
        assert client.call("decision_add", spec=fw.NOTES, question=first)[1] is False
        assert client.call("decision_add", spec=fw.NOTES, question=second)[1] is False  # a log the kit wrote is added to
        written = snapshot(root)
        text, failed = client.call("decision_add", spec=fw.NOTES, question=second)  # the same arguments again
        assert failed is False and snapshot(root) == written, "a second call with the same arguments changes neither file"

        log = root / fw.LOG
        log.write_bytes(written[fw.LOG].replace(b"\n", b"\r\n"))  # Windows line ends, as git may check the file out
        text, failed = client.call("decision_add", spec=fw.NOTES, question=third)
        assert failed is False, text
        kept = log.read_text(encoding="utf-8")
        assert [entry["title"] for entry in yaml.safe_load(kept)["entries"]] == [first, second, third]

        ours = log.read_bytes()
        for changed in (ours + b"# The owner asks that the notes stay private.\n",
                        re.sub(rb"(title: Is a note kept after its author leaves\?\n)", rb"\1  why: ''\n", ours, count=1)):
            assert changed != ours
            log.write_bytes(changed)
            before = snapshot(root)
            text, failed = client.call("decision_add", spec=fw.NOTES, question="Is a deleted note kept for a year?")
            assert failed is True and "would not write again" in text and "agentic.py decision add" in text, text
            assert snapshot(root) == before, "a refusal leaves both logs as they were, byte for byte"
        client.close()


# ── HNT-5: the documents ────────────────────────────────────────────────────────

def test_AC_004_the_documents_give_the_hints_and_say_they_are_hints(tmp_path):
    readme = (ROOT / "extensions" / "agentic-mcp" / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Hints", 1)[1].split("\n## ", 1)[0]
    root = fw.project(tmp_path / "project")
    for name in {tool["name"] for tool in listed(root, "2026-07-28", write=True)}:
        assert f"`{name}`" in section, name
    for word in ("hints", "trust", "mcp-tool-hints.md", "readOnlyHint", "openWorldHint", "destructiveHint", "idempotentHint"):
        assert word in section, word
    for doc in ("docs/design/mcp-server.md", "docs/design/mcp-first-write.md"):
        assert "mcp-tool-hints.md" in (ROOT / doc).read_text(encoding="utf-8"), doc
    assert "would not write again" in (ROOT / "docs" / "limits.md").read_text(encoding="utf-8")
