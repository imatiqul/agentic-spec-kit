"""What GitHub Copilot's review of HealthQCopilot's pull request 89 found (HQR-1 to HQR-4,
docs/design/healthqcopilot-89-review.md).

Each test is named after the acceptance criterion it proves. For HQR-1 the MCP server is started as a client starts it,
with the helpers of tests/test_mcp.py and the project of tests/test_mcp_first_write.py. For HQR-2 `decision_add` is called
in this process, so that one file can be made unreadable for one call. HQR-3 and HQR-4 take the demo's project of
tests/test_both_ways_to_record.py, with G1 recorded from review 2 by `record --change`. For HQR-7 a link takes a log's place
while a call runs: the stand-in for the kit's `propose` puts it there, which is the moment after the tool's own checks.
For AC-009 the link comes later still: just before the file is opened, after the kit's own question, where only the open
itself can refuse it.
Run: python -m pytest tests/test_healthqcopilot_89_review.py -q
"""
import json
import os
import pathlib
import re
import stat
import subprocess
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
    """Reading this one file fails, as reading a file that another program holds open can on Windows: for the kit's reader,
    and for the server's own read of a log, which follows no link (HQR-7)."""
    held, read, own = os.path.normcase(str(path)), pathlib.Path.read_bytes, tools._read_own

    def refusing(self):
        if os.path.normcase(str(self)) == held:
            raise PermissionError(13, "Permission denied", str(self))
        return read(self)

    def refusing_own(file):
        if os.path.normcase(str(file)) == held:
            raise PermissionError(13, "Permission denied", str(file))
        return own(file)
    monkeypatch.setattr(pathlib.Path, "read_bytes", refusing)
    monkeypatch.setattr(tools, "_read_own", refusing_own)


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


# ── HQR-5: an evidence file is a file in the project ────────────────────────────

def watching(monkeypatch, target):
    """The paths that are opened and lead to `target`, as the kit opens a file of the working tree."""
    opened, real, aim = [], pathlib.Path.open, os.path.normcase(str(Path(target).resolve()))

    def watched(self, *args, **kwargs):
        if os.path.normcase(str(Path(self).resolve())) == aim:
            opened.append(str(self))
        return real(self, *args, **kwargs)
    monkeypatch.setattr(pathlib.Path, "open", watched)
    return opened


def g5(root, files):
    """A G5 record of 021-notes that lists these evidence files, with the hash they have now."""
    digest = core.evidence_hash(core.Source(root), fw.NOTES, "G5", files)
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    record = {"schema": "agentic-decision/1", "spec": fw.NOTES, "gate": "G5", "decision": "approve", "commit": head,
              "evidence": {"hash": digest, "files": files},
              "approvals": [{"reviewer": "pat", "role": "tech-lead", "review_ref": "pull/1#review-1"}]}
    path = root / core.KIT_DIR / "decisions" / fw.NOTES / "G5.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(record, sort_keys=False), encoding="utf-8", newline="\n")


def listed(root):
    """decisions_list for 021-notes, called in this process: the answer and its G5 row."""
    text = tools.decisions_list(tools.Project(root), {"spec": fw.NOTES}, decision_log.entries)
    answer = json.loads(text)
    return text, answer, next(row for row in answer["decisions"] if row["path"].endswith("/G5.yml"))


def test_AC_005_an_evidence_file_that_leads_out_of_the_project_or_cannot_be_read_is_refused(tmp_path, monkeypatch):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    g5(root, [fw.LOG])
    assert listed(root)[2]["evidence_unchanged"] is True, "the log as it was recorded"

    log = root / fw.LOG
    outside = tmp_path / "outside" / "decision-log.yml"
    outside.parent.mkdir()
    outside.write_bytes(log.read_bytes().replace(fw.ASKED.encode(), f"Is {CANARY} read?".encode()))
    log.unlink()
    try:
        os.symlink(outside, log)
    except (OSError, NotImplementedError) as wrong:
        pytest.skip(f"this system would not make a link ({wrong}), so the half about links was not tried")
    with monkeypatch.context() as patch:
        opened = watching(patch, outside)
        text, answer, row = listed(root)
        assert opened == [], "the file outside the project is not opened"
    assert row["evidence_unchanged"] is False and row["record"]["gate"] == "G5", row
    assert CANARY not in text and "a link leads it out of the project" in answer["decision_log"]["refused"]
    for files in ([fw.LOG], ["../outside/decision-log.yml"]):
        with pytest.raises(core.KitError) as refused:
            core.evidence_hash(core.Source(root), fw.NOTES, "G5", files)
        assert "leads out of the project" in str(refused.value), files

    plain = fw.project(tmp_path / "unreadable")
    first_entry(plain)
    tasks = f"specs/{fw.NOTES}/tasks.md"
    g5(plain, [tasks, fw.LOG])
    for rel in (tasks, fw.LOG):
        with monkeypatch.context() as patch:
            unreadable(patch, (plain / rel).resolve())
            text, answer, row = listed(plain)
            assert row["evidence_unchanged"] is False, (rel, row)
            with pytest.raises(core.KitError) as refused:
                core.evidence_hash(core.Source(plain), fw.NOTES, "G5", [rel])
            assert f"evidence file {rel} could not be read" in str(refused.value), str(refused.value)
        if rel == fw.LOG:
            assert answer["decision_log"]["path"] == fw.LOG and "could not be read" in answer["decision_log"]["refused"], answer["decision_log"]
        else:
            assert [entry["title"] for entry in answer["decision_log"]] == [fw.ASKED]


# ── HQR-6: decision_add opens a log only where it is a regular file ─────────────

def within(seconds, call):
    """What `call` returned or raised, or None where it had not ended after `seconds`."""
    import threading
    ended = {}

    def run():
        try:
            ended["value"] = call()
        except BaseException as wrong:  # noqa: BLE001 (the test reads it)
            ended["raised"] = wrong
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(seconds)
    return None if worker.is_alive() else ended


def release(fifo):
    """Let a reader that waits on the FIFO go on: open it for writing, and close it."""
    try:
        os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
    except OSError:
        pass


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="this system has no FIFOs")
def test_AC_006_a_fifo_at_a_log_s_path_is_refused_without_being_opened(tmp_path):
    proposed = []

    def fails(ctx, spec, questions, writer, **kwargs):
        proposed.append(questions)
        raise OSError("the disk is full")

    for rel in (fw.AUDIT, fw.LOG):
        for question in (QUESTION, fw.ASKED):  # a new question, and one the log holds already
            root = fw.project(tmp_path / f"{rel.rsplit('/', 1)[-1]}-{len(question)}")
            first_entry(root)
            (root / rel).unlink()
            os.mkfifo(root / rel)
            ended = within(10, lambda: tools.decision_add(tools.Project(root), {"spec": fw.NOTES, "question": question}, fails))
            if ended is None:
                release(root / rel)
            assert ended is not None, f"decision_add was still waiting on the FIFO at {rel} after 10 seconds"
            refused = ended.get("raised")
            assert isinstance(refused, tools.Refused) and f"{rel} is there and could not be read" in str(refused), ended
            assert proposed == [] and stat.S_ISFIFO(os.lstat(root / rel).st_mode), "nothing is proposed, and the FIFO is left there"

    root = fw.project(tmp_path / "taken")
    first_entry(root)
    audit = root / fw.AUDIT

    def takes_the_audit_log(ctx, spec, questions, writer, **kwargs):  # while the call runs, a FIFO takes the audit log's place
        audit.unlink()
        os.mkfifo(audit)
        raise OSError("the disk is full")
    ended = within(10, lambda: tools.decision_add(tools.Project(root), {"spec": fw.NOTES, "question": QUESTION}, takes_the_audit_log))
    if ended is None:
        release(audit)
    assert ended is not None, "the rollback was still waiting on the FIFO after 10 seconds"
    said = str(ended.get("raised"))
    assert f"{fw.AUDIT} could not be put back as it was before the call (it is no longer a regular file)" in said, said


# ── HQR-7: no log is written, and none is put back, through a link ──────────────

BOTH_LOGS = pytest.mark.parametrize("rel", [fw.LOG, fw.AUDIT], ids=["decision-log", "audit-log"])
THEIRS = b"a file of the person's own, outside the project\n"


@pytest.fixture(params=["one-step", "two-steps"])
def way(request, monkeypatch):
    """Each test of HQR-7 runs both ways: as this system opens a file, which on Linux and macOS refuses a link in the open
    itself, and in two steps, the question and then the open, as on a system that cannot open a file so (Windows)."""
    if request.param == "two-steps":
        monkeypatch.setattr(core, "NOFOLLOW", 0, raising=False)  # raising=False: on code without the switch the test still runs
        monkeypatch.setattr(tools, "_NOFOLLOW", 0, raising=False)
    return request.param


def linked(target, path):
    """A link to `target` at `path`, in place of what is there. Where the system makes no link, the test is skipped."""
    if os.path.lexists(path):
        os.unlink(path)
    try:
        os.symlink(target, path)
    except (OSError, NotImplementedError) as wrong:
        pytest.skip(f"this system would not make a link ({wrong}), so no link could take a log's place")


def other_log(rel):
    return fw.AUDIT if rel == fw.LOG else fw.LOG


@BOTH_LOGS
def test_AC_007_the_rollback_writes_through_no_link_and_names_the_log(tmp_path, rel, way):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    target = tmp_path / "theirs.txt"
    target.write_bytes(THEIRS)
    other = (root / other_log(rel)).read_bytes()

    def a_link_then_the_failure(ctx, spec, questions, writer, **kwargs):  # while the call runs, a link takes the log's place
        linked(target, root / rel)
        raise OSError("the disk is full")
    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(tools.Project(root), {"spec": fw.NOTES, "question": QUESTION}, a_link_then_the_failure)
    said = str(refused.value)
    assert target.read_bytes() == THEIRS, "the file outside the project is as it was: nothing is written through the link"
    assert os.path.islink(root / rel), "the link is left as it is"
    assert f"{rel} could not be put back as it was before the call (a link is at its path now" in said, said
    assert "nothing was written" not in said.lower(), said
    assert (root / other_log(rel)).read_bytes() == other, "the other log is as it was"


def test_AC_007_a_link_where_no_log_was_is_left_and_named(tmp_path, way):
    root = fw.project(tmp_path / "project")  # no decision log and no audit log yet
    target = tmp_path / "theirs.txt"
    target.write_bytes(THEIRS)

    def a_link_then_the_failure(ctx, spec, questions, writer, **kwargs):
        linked(target, root / fw.LOG)
        raise OSError("the disk is full")
    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(tools.Project(root), {"spec": fw.NOTES, "question": QUESTION}, a_link_then_the_failure)
    said = str(refused.value)
    assert target.read_bytes() == THEIRS and os.path.islink(root / fw.LOG), "the call did not make the link, and does not remove it"
    assert f"{fw.LOG} could not be put back as it was before the call (a link is at its path now" in said, said
    assert "nothing was written" not in said.lower() and not (root / fw.AUDIT).exists(), said


@BOTH_LOGS
def test_AC_007_the_kit_writes_no_log_through_a_link_put_there_after_the_checks(tmp_path, rel, way):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    target = tmp_path / "outside" / rel.rsplit("/", 1)[-1]
    target.parent.mkdir()
    target.write_bytes((root / rel).read_bytes())  # what the log held: a log the kit can read, so only the link stops it
    held, other = target.read_bytes(), (root / other_log(rel)).read_bytes()

    def a_link_then_the_kit_s_own_write(ctx, spec, questions, writer, **kwargs):  # after the tool's checks, and no failure
        linked(target, root / rel)
        return decision_log.propose(ctx, spec, questions, writer, **kwargs)
    with pytest.raises((tools.Refused, core.KitError)) as refused:
        tools.decision_add(tools.Project(root), {"spec": fw.NOTES, "question": QUESTION}, a_link_then_the_kit_s_own_write)
    said = str(refused.value)
    assert target.read_bytes() == held, "the kit wrote nothing through the link"
    assert f"{rel} is a link" in said and "nothing was written through it" in said, said
    assert (root / other_log(rel)).read_bytes() == other, "and the other log is as it was"


@BOTH_LOGS
def test_AC_007_a_link_at_a_log_s_path_is_refused_wherever_it_leads(tmp_path, rel, way):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    moved = root / (rel + ".kept")  # a file in the project, and the log's path a link to it
    os.replace(root / rel, moved)
    linked(moved.name, root / rel)
    assert (root / rel).read_bytes() == moved.read_bytes(), "the link leads to a file in the project"
    held, other = moved.read_bytes(), (root / other_log(rel)).read_bytes()

    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(tools.Project(root), {"spec": fw.NOTES, "question": QUESTION}, decision_log.propose)
    assert f"nothing was written: {rel} is a link" in str(refused.value) and "wherever the link leads" in str(refused.value), str(refused.value)
    assert moved.read_bytes() == held and (root / other_log(rel)).read_bytes() == other

    code, text = tcs.kit(root, "decision", "add", "--spec", fw.NOTES, "--title", QUESTION)  # a person's command is held to it too
    assert code == 2 and f"{rel} is a link" in text and "Nothing was written." in text, text
    assert moved.read_bytes() == held and (root / other_log(rel)).read_bytes() == other, "neither wrote anything"
    with pytest.raises(core.KitError, match="is a link"):
        core.open_log(root, rel, "a")


# ── HQR-8: the documents say what the rule about links holds against ────────────

def test_AC_008_the_documents_say_what_the_rule_about_links_holds_against():
    guard = "no guard against a program that changes the working copy while a call runs"
    confine = "give the server the confinement the agent has"
    for rel in ("docs/limits.md", "extensions/agentic-mcp/README.md"):
        text = " ".join((ROOT / rel).read_text(encoding="utf-8").split())
        for words in (guard, "made when a call reads the tree", "the folders above a log", confine):
            assert words in text, (rel, words)
    note = next(line for line in (ROOT / "docs" / "design" / "mcp-server.md").read_text(encoding="utf-8").splitlines()
                if line.startswith("MCP-18 got a note on 2026-11-29"))
    for words in (guard, "made when a call reads the tree", "the folders above a log", confine, "HQR-8"):
        assert words in note, words


# ── HQR-7 in one step (AC-009): a link that comes after the question, just before the open ──

ONE_STEP = pytest.mark.skipif(not getattr(os, "O_NOFOLLOW", 0),
                              reason="this system cannot open a file without following a link: there the question and the open "
                                     "are two steps, and the tests of AC-007 run that way")


def link_just_before_the_open(monkeypatch, path, target, to_write=None):
    """Just before the next `os.open` of this path, a link to `target` takes the file's place: after every question the kit
    or the tool has asked of the path by then. With `to_write`, only an open to write (True) or to read (False) counts.
    Gives a list that holds the flags of that open once it has happened."""
    real, aim, seen = os.open, os.path.normcase(str(path)), []

    def opening(file, flags, *args, **kwargs):
        if not seen and isinstance(file, (str, os.PathLike)) and os.path.normcase(os.fspath(file)) == aim \
                and to_write in (None, bool(flags & (os.O_WRONLY | os.O_RDWR))):
            seen.append(flags)
            linked(target, path)
        return real(file, flags, *args, **kwargs)
    monkeypatch.setattr(os, "open", opening)
    return seen


@ONE_STEP
@pytest.mark.parametrize("mode", ["w", "a"], ids=["decision_log.write", "audit_append"])
def test_AC_009_a_writer_refuses_a_link_that_comes_just_before_its_open(tmp_path, monkeypatch, mode):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    project = tools.Project(root)
    rel = fw.LOG if mode == "w" else fw.AUDIT
    target = tmp_path / "outside" / rel.rsplit("/", 1)[-1]
    target.parent.mkdir()
    target.write_bytes((project.root / rel).read_bytes())
    held = target.read_bytes()
    doc = decision_log.load(project.context(), fw.NOTES)
    seen = link_just_before_the_open(monkeypatch, project.root / rel, target)
    with pytest.raises(core.KitError, match=f"{re.escape(rel)} is a link"):
        if mode == "w":
            decision_log.write(project.context(), fw.NOTES, doc)
        else:
            core.audit_append(project.root, fw.NOTES, {"type": "kit", "id": "test"}, "test.entry")
    assert seen and seen[0] & os.O_NOFOLLOW, "the link came after the kit's question, and the open was asked not to follow one"
    assert bool(seen[0] & os.O_TRUNC) == (mode == "w") and bool(seen[0] & os.O_APPEND) == (mode == "a"), "in this writer's mode"
    assert target.read_bytes() == held, "nothing was written through the link, and nothing of the file was cut off"
    assert os.path.islink(project.root / rel)


@ONE_STEP
@BOTH_LOGS
def test_AC_009_the_snapshot_reads_nothing_through_a_link_that_comes_just_before_its_open(tmp_path, monkeypatch, rel):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    project = tools.Project(root)
    target = tmp_path / "theirs.txt"
    target.write_bytes(THEIRS)
    proposed = []

    def never(ctx, spec, questions, writer, **kwargs):
        proposed.append(questions)
        raise OSError("the disk is full")
    seen = link_just_before_the_open(monkeypatch, project.root / rel, target, to_write=False)
    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(project, {"spec": fw.NOTES, "question": QUESTION}, never)
    assert seen and seen[0] & os.O_NOFOLLOW and not seen[0] & (os.O_WRONLY | os.O_RDWR), "the snapshot's read, asked not to follow a link"
    assert f"nothing was written: {rel} is a link" in str(refused.value), str(refused.value)
    assert proposed == [] and target.read_bytes() == THEIRS


@ONE_STEP
@BOTH_LOGS
@pytest.mark.parametrize("step", ["read", "write"])
def test_AC_009_the_rollback_follows_no_link_that_comes_just_before_its_open(tmp_path, monkeypatch, rel, step):
    root = fw.project(tmp_path / "project")
    first_entry(root)
    project = tools.Project(root)
    target = tmp_path / "theirs.txt"
    target.write_bytes(THEIRS)
    armed = []

    def part_of_a_change_then_the_failure(ctx, spec, questions, writer, **kwargs):
        with (project.root / rel).open("ab") as fh:  # the call wrote part of a change, so the rollback has something to put back
            fh.write(b"part of a change\n")
        armed.append(link_just_before_the_open(monkeypatch, project.root / rel, target, to_write=(step == "write")))
        raise OSError("the disk is full")
    with pytest.raises(tools.Refused) as refused:
        tools.decision_add(project, {"spec": fw.NOTES, "question": QUESTION}, part_of_a_change_then_the_failure)
    seen, said = armed[0], str(refused.value)
    assert seen and seen[0] & os.O_NOFOLLOW and bool(seen[0] & (os.O_WRONLY | os.O_RDWR)) == (step == "write"), "the rollback's own open"
    assert target.read_bytes() == THEIRS, "the file outside the project is as it was"
    assert f"{rel} could not be put back as it was before the call (a link is at its path now" in said, said
    assert "nothing was written" not in said.lower(), said
