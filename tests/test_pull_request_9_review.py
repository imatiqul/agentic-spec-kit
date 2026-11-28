"""What GitHub Copilot's review of pull request 9 found (PNR-1 to PNR-3, docs/design/pull-request-9-review.md).

Each test is named after the acceptance criterion it proves. The MCP server is started as a client starts it and spoken to
line by line, with the helpers of tests/test_mcp.py and the project of tests/test_mcp_first_write.py; the GitHub adapter is
given what `gh` prints through a stand-in for the process it starts. PNR-4 is the review of pull request 10, which carries
the first three.
Run: python -m pytest tests/test_pull_request_9_review.py -q
"""
import json
import types
from pathlib import Path

import pytest
import yaml

import test_mcp as tm
import test_mcp_first_write as fw
import test_mcp_tool_hints as th
from agentic_kit import adapters, selftest
from agentic_kit.core import KitError
from agentic_kit_mcp import tools

ROOT = Path(__file__).resolve().parents[1]


# ── PNR-1: decision_add compares bytes ──────────────────────────────────────────

def test_AC_001_a_log_with_bytes_that_are_not_utf_8_is_refused_and_left_as_it_is(tmp_path):
    root = fw.project(tmp_path / "project")
    log = root / fw.LOG
    with fw.writing(root) as client:
        client.open()
        assert client.call("decision_add", spec=fw.NOTES, question=fw.ASKED)[1] is False
        ours = log.read_bytes()
        assert b"empty" in ours
        for changed in (ours.replace(b"empty", b"\xe9mpty", 1),  # one byte that is not UTF-8, inside an entry's title
                        b"\xef\xbb\xbf" + ours):                 # a byte-order mark in front
            log.write_bytes(changed)
            before = th.snapshot(root)
            text, failed = client.call("decision_add", spec=fw.NOTES, question="Is a deleted note kept for a year?")
            assert failed is True and "would not write again" in text and "not UTF-8" in text, text
            assert th.snapshot(root) == before, "a refusal leaves both logs as they were, byte for byte"
        log.write_bytes(ours.replace(b"\n", b"\r\n"))  # the kit's own form with Windows line ends is still added to
        text, failed = client.call("decision_add", spec=fw.NOTES, question="Is a note kept after its author leaves?")
        assert failed is False, text
        assert [entry["title"] for entry in yaml.safe_load(log.read_text(encoding="utf-8"))["entries"]] == \
            [fw.ASKED, "Is a note kept after its author leaves?"]
        client.close()


# ── PNR-2: a server is held to what it said when it started ────────────────────

def test_AC_002_a_server_that_said_closed_refuses_a_call_that_would_reach_further(tmp_path):
    root = th.with_adapter(fw.project(tmp_path / "project"), "file")
    with tm.server(root) as client:
        client.open()
        hints = {tool["name"]: tool["annotations"]["openWorldHint"] for tool in client.ask("tools/list")["result"]["tools"]}
        assert hints["checks_run"] is False and hints["changeset_get"] is False
        text, failed = client.call("checks_run", ids=["CK-GATE-RECORD"])
        assert failed is False, text

        th.with_adapter(root, "github")
        for name, arguments in (("checks_run", {"ids": ["CK-GATE-RECORD"]}), ("changeset_get", {"spec": fw.NOTES})):
            text, failed = client.call(name, **arguments)
            assert failed is True and text.startswith("this server said, when it started") and "Start the server again" in text, (name, text)
            assert tools.HELD in text, name

        th.with_adapter(root, "file")
        text, failed = client.call("checks_run", ids=["CK-GATE-RECORD"])
        assert failed is False, text
        client.close()


# ── PNR-3: what gh prints, one page or many ─────────────────────────────────────

def test_AC_003_the_adapter_joins_lists_that_gh_prints_one_after_another(monkeypatch):
    printed = {}
    monkeypatch.setattr(adapters.shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(adapters.subprocess, "run",
                        lambda command, **kwargs: types.SimpleNamespace(returncode=0, stdout=printed["out"], stderr=""))
    github = adapters.GitHubAdapter("example/demo")
    path = "repos/example/demo/pulls/1/reviews"
    for out, expected in (('[{"id": 1}, {"id": 2}]\n[{"id": 3}]\n', [{"id": 1}, {"id": 2}, {"id": 3}]),  # two pages, as an older gh prints them
                          ('[{"id": 1}][{"id": 2}]', [{"id": 1}, {"id": 2}]),
                          ('[{"id": 1}, {"id": 2}]', [{"id": 1}, {"id": 2}]),                         # one list, as gh 2.89.0 prints them
                          ('{"full_name": "example/demo"}', {"full_name": "example/demo"}),
                          ("", None)):
        printed["out"] = out
        assert github._gh(path) == expected, out
    for out in ('{"a": 1}\n{"b": 2}', "not JSON at all"):
        printed["out"] = out
        with pytest.raises(KitError) as refused:
            github._gh(path)
        assert path in str(refused.value), out

    spec = (ROOT / "docs" / "design" / "both-ways-to-record.md").read_text(encoding="utf-8")
    for words in ("2.89.0", "--slurp", "one after another", "PNR-3"):
        assert words in spec, words


# ── PNR-4: a server that says closed holds the kit to the file adapter ──────────

def test_AC_004_the_hold_keeps_a_call_closed_when_kit_yml_changes_after_the_guard(tmp_path, monkeypatch):
    root = th.with_adapter(fw.project(tmp_path / "project"), "file")
    monkeypatch.setenv(adapters.HOLD, "file")  # as the server sets it, when it starts saying closed
    built = {tool.name: tool for tool in tools.build(root, tm.LOADED, writes=(), remote=False)}
    th.with_adapter(root, "github")                                # kit.yml changes after the server started ...
    monkeypatch.setattr(tools, "reaches_out", lambda project: False)  # ... and PNR-2's guard still finds file: the race
    started, run = [], adapters.subprocess.run
    def watched(command, *args, **kwargs):
        if command and command[0] == "gh":
            started.append(command)
        return run(command, *args, **kwargs)
    monkeypatch.setattr(adapters.subprocess, "run", watched)

    text = built["checks_run"].run({"ids": ["CK-APPROVER"]})
    report = json.loads(text[: -len(tools.NOTICE)] if text.endswith(tools.NOTICE) else text)
    row = next(row for row in report["results"] if row["check"] == "CK-APPROVER")
    assert row["ok"] is False and "held to the file enforcement adapter" in str(row["not_run"]), row  # not run, and why
    page = built["changeset_get"].run({"spec": fw.NOTES})
    assert "held to the file enforcement adapter" in page, page[-1500:]
    assert started == [], "gh was started"

    with pytest.raises(KitError) as refused:
        adapters.enforcement(selftest.context(root))
    assert "held to the file enforcement adapter" in str(refused.value)
    th.with_adapter(root, "file")
    assert isinstance(adapters.enforcement(selftest.context(root)), adapters.FileAdapter)

    monkeypatch.delenv(adapters.HOLD)
    for adapter, holds in (("file", True), ("github", False)):
        th.with_adapter(root, adapter)
        with tm.server(root) as client:
            client.open()
            client.close()
            said = client.said()
        assert ("with the enforcement adapter held to file," in said) is holds, (adapter, said)
