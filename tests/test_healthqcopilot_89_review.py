"""What GitHub Copilot's review of HealthQCopilot's pull request 89 found (HQR-1 to HQR-4,
docs/design/healthqcopilot-89-review.md).

Each test is named after the acceptance criterion it proves. For HQR-1 the MCP server is started as a client starts it,
with the helpers of tests/test_mcp.py and the project of tests/test_mcp_first_write.py. For HQR-2 `decision_add` is called
in this process, so that one file can be made unreadable for one call. HQR-3 and HQR-4 take the demo's project of
tests/test_both_ways_to_record.py, with G1 recorded from review 2 by `record --change`.
Run: python -m pytest tests/test_healthqcopilot_89_review.py -q
"""
import json
import os
import pathlib
from pathlib import Path

import pytest
import yaml

import test_both_ways_to_record as bw
import test_changeset as tcs
import test_connect as tc
import test_mcp as tm
import test_mcp_first_write as fw
from agentic_kit import core, decision_log, demo
from agentic_kit_mcp import tools

ROOT = Path(__file__).resolve().parents[1]
CANARY = "c4n4ry-from-outside"
QUESTION = "Is a deleted note kept for a year?"


def first_entry(root):
    """The spec 021-notes with one question in its decision log, and so with an audit log, as a first call writes them."""
    with fw.writing(root) as client:
        client.open()
        assert client.call("decision_add", spec=fw.NOTES, question=fw.ASKED)[1] is False
        client.close()
    assert (root / fw.LOG).is_file() and (root / fw.AUDIT).is_file()


# ── HQR-1: decisions_list asks where the decision log's link leads ──────────────

def test_AC_001_a_decision_log_that_a_link_leads_out_of_the_project_is_not_read(tmp_path):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    log = root / fw.LOG
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "decision-log.yml").write_bytes(log.read_bytes().replace(fw.ASKED.encode(), f"Is {CANARY} read?".encode()))
    with tm.server(root) as client:
        client.open()
        text, failed = client.call("decisions_list", spec=fw.NOTES)
        assert failed is False and [entry["title"] for entry in json.loads(text)["decision_log"]] == [fw.ASKED], text

        log.unlink()
        try:
            os.symlink(outside / "decision-log.yml", log)
        except (OSError, NotImplementedError) as wrong:
            pytest.skip(f"this system would not make a link ({wrong}), so the half about links was not tried; the half before it passed")
        ctx = tools.Project(root).context()
        assert CANARY in json.dumps(decision_log.entries(ctx, fw.NOTES)), "the kit reads through the link, so the server is what must not"
        text, failed = client.call("decisions_list", spec=fw.NOTES)
        client.close()
    assert failed is False, text
    refused = json.loads(text)["decision_log"]
    assert refused["path"] == fw.LOG and "a link leads it out of the project" in refused["refused"], refused
    assert CANARY not in text, "no word of the file outside the project is in the answer"

    rule = next(line for line in (ROOT / "docs" / "design" / "mcp-server.md").read_text(encoding="utf-8").splitlines()
                if line.startswith("| MCP-18 |"))
    assert "the decision log of a spec (HQR-1)" in rule, rule
    limits = (ROOT / "docs" / "limits.md").read_text(encoding="utf-8")
    said = next(line for line in limits.splitlines() if "(MCP-18, HQR-1)" in line)
    assert all(f"`{name}`" in said for name in ("changeset_get", "context_pack", "search", "checks_run")), said


# ── HQR-2: decision_add reads both logs first, and removes only what it made ────

def unreadable(monkeypatch, path):
    """Reading this one file fails, as reading a file that another program holds open can on Windows."""
    held, read = os.path.normcase(str(path)), pathlib.Path.read_bytes

    def refusing(self):
        if os.path.normcase(str(self)) == held:
            raise PermissionError(13, "Permission denied", str(self))
        return read(self)
    monkeypatch.setattr(pathlib.Path, "read_bytes", refusing)


def both(root):
    return {rel: (root / rel).read_bytes() if (root / rel).is_file() else None for rel in (fw.LOG, fw.AUDIT)}


def test_AC_002_a_log_that_cannot_be_read_is_refused_and_the_rollback_removes_only_what_the_call_made(tmp_path, monkeypatch):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    project = tools.Project(root)
    proposed = []

    def fails(ctx, spec, questions, writer, **kwargs):  # a proposal that writes part of the change, then fails
        proposed.append(questions)
        for rel in (fw.LOG, fw.AUDIT):
            path = project.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"part of a change\n")
        raise OSError("the disk is full")

    before = both(root)
    for rel in (fw.LOG, fw.AUDIT):
        with monkeypatch.context() as patch:
            unreadable(patch, project.root / rel)
            with pytest.raises(tools.Refused) as refused:
                tools.decision_add(project, {"spec": fw.NOTES, "question": QUESTION}, fails)
        said = str(refused.value)
        assert said.startswith("nothing was written") and f"{rel} is there and could not be read" in said, said
        assert proposed == [], "nothing is proposed"
        assert both(root) == before, f"both logs are as they were, byte for byte, with {rel} unreadable"

    folder = fw.project(tmp_path / "folder")
    (folder / fw.LOG).mkdir(parents=True)
    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(tools.Project(folder), {"spec": fw.NOTES, "question": QUESTION}, fails)
    assert f"{fw.LOG} is there and could not be read" in str(refused.value), str(refused.value)
    assert proposed == [] and (folder / fw.LOG).is_dir()

    fresh = fw.project(tmp_path / "fresh")
    project = tools.Project(fresh)
    assert both(fresh) == {fw.LOG: None, fw.AUDIT: None}
    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(project, {"spec": fw.NOTES, "question": QUESTION}, fails)
    assert "nothing was written" in str(refused.value) and len(proposed) == 1, str(refused.value)
    assert both(fresh) == {fw.LOG: None, fw.AUDIT: None}, "the files the call made are removed again"


# ── HQR-3, HQR-4: a record is kept only where CK-GATE-RECORD finds it sound ──────

BROKEN = (("no-commit", lambda record: record.update(commit=""), "the decision is not tied to a commit"),
          ("no-files", lambda record: record["evidence"].update(files=[]), "the decision lists no evidence files"),
          ("unknown-commit", lambda record: record.update(commit="e" * 40), "is not in this repository"))


def faults(root):
    """What CK-GATE-RECORD finds wrong with the gate's record."""
    return [found.message for found in bw.run(root, "CK-GATE-RECORD").findings if found.path == bw.RECORD]


def with_connect(root):
    """`connect mirror` reads connect.yml; the demo's project has none."""
    code, out = tc.cli(root, "connect", "init", "--write")
    assert code == 0, out


def broken(root, change, fault):
    path = root / bw.RECORD
    record = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(record)
    path.write_text(yaml.safe_dump(record, sort_keys=False), encoding="utf-8", newline="\n")
    assert any(fault in said for said in faults(root)), faults(root)


@pytest.mark.parametrize("name, change, fault", BROKEN, ids=[case[0] for case in BROKEN])
def test_AC_003_record_writes_anew_a_record_that_ck_gate_record_rejects(tmp_path, name, change, fault):
    root = tmp_path / name
    reviewed, line, recorded = bw.project(root)
    assert faults(root) == []
    broken(root, change, fault)
    code, text = tcs.kit(root, "record", "--spec", bw.SPEC, "--gate", bw.GATE, "--change", bw.CHANGE)
    assert code == 0 and "wrote" in text and "recorded already" not in text, text
    assert faults(root) == [], "the record is sound now"
    written = yaml.safe_load((root / bw.RECORD).read_text(encoding="utf-8"))
    assert written["commit"] == reviewed and written["superseded"][-1]["decision"] == "approve", written

    record, audit = root / bw.RECORD, root / core.KIT_DIR / f"audit/{bw.SPEC}.jsonl"
    before = (record.read_bytes(), audit.read_bytes())
    bw.reviews(root, lambda found: (bw.dismiss(found), found.append(demo._review(3, demo.PERSON, recorded, line))))
    code, text = tcs.kit(root, "record", "--spec", bw.SPEC, "--gate", bw.GATE, "--change", bw.CHANGE)
    assert code == 0 and "review 3 (for review 2, which was dismissed)" in text and "Nothing was written" in text, text
    assert (record.read_bytes(), audit.read_bytes()) == before, "a sound record whose review was dismissed is kept (BWR-3)"


@pytest.mark.parametrize("name, change, fault", BROKEN, ids=[case[0] for case in BROKEN])
def test_AC_004_connect_mirror_records_again_a_record_that_ck_gate_record_rejects(tmp_path, name, change, fault):
    root = tmp_path / name
    reviewed, _, _ = bw.project(root)
    with_connect(root)
    broken(root, change, fault)
    code, out = tc.cli(root, "connect", "mirror", "--change", bw.CHANGE, "--write")
    assert code == 0 and f"{bw.SPEC} {bw.GATE}: approve - recorded" in out, out
    assert faults(root) == [], out
    assert yaml.safe_load((root / bw.RECORD).read_text(encoding="utf-8"))["commit"] == reviewed


def test_AC_004_connect_mirror_skips_a_gate_whose_record_is_sound(tmp_path):
    root = tmp_path / "sound"
    bw.project(root)
    with_connect(root)
    record = root / bw.RECORD
    before = record.read_bytes()
    code, out = tc.cli(root, "connect", "mirror", "--change", bw.CHANGE, "--write")
    assert code == 0 and f"{bw.SPEC} {bw.GATE}: approve - recorded" not in out, out
    assert record.read_bytes() == before
