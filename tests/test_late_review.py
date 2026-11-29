"""Tests for docs/design/late-review.md (LRV-1 to LRV-10): a review that comes after the merge, approval lines in the
message of a merge commit, and a line in a review that does not count.

No test reaches GitHub. The pull requests and their reviews come from the file adapter's stand-in. The job's script is
run with bash, a stand-in for `gh`, a stand-in for the kit and a local repository, as PRV-9's test runs it.
Run: python -m pytest tests/test_late_review.py -q
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions" / "agentic" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agentic_kit import core, selftest  # noqa: E402
from agentic_kit.__main__ import _evidence_files, stated_reviews  # noqa: E402

core.load_plugins(ROOT / "extensions" / "agentic" / "scripts")

import test_both_ways_to_record as tbw  # noqa: E402  (the sample with its pull request merged)
import test_changeset as tcs  # noqa: E402  (what the stand-in for GitHub holds)
import test_connect as tc  # noqa: E402  (a review added to the sample, and the command)

SPEC, MERGED, CONNECT_FLOW = selftest.SPEC, tbw.MERGED, tbw.CONNECT_FLOW


def flat(text):
    return " ".join(text.split())


def git(root, *words):
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                           "-c", "core.autocrlf=false", *words], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def waiting_at_g6(tmp_path, name, **pull):
    """The sample with G6 open and its pull request merged, unless `pull` says otherwise. The project and G6's line."""
    root = tbw.sample(tmp_path, name, **pull)
    return root, core.approval_line("G6", "approve", tc._open_g6(root))


def approve(root, line, **review):
    tc._review(root, id="95", reviewer="bob", state="APPROVED", body="Read after the merge.\n" + line, **review)


def merged_repository(root, message="Merge pull request #1 from demo/feature", onto="main"):
    """The sample as a git repository: a base on `main`, the reviewed commit on a branch of its own, and a merge commit
    with this message on `onto`. `main` is checked out at the end. Gives (reviewed, merged)."""
    git(root, "init", "-q")
    git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "the base")
    git(root, "switch", "-qc", "feature")
    (root / "notes.txt").write_text("a change that was reviewed\n", encoding="utf-8", newline="\n")
    git(root, "add", "notes.txt")
    git(root, "commit", "-qm", "the reviewed change")
    reviewed = git(root, "rev-parse", "HEAD")
    git(root, "switch", "-q", "main")
    if onto != "main":
        git(root, "switch", "-qc", onto)
    git(root, "merge", "-q", "--no-ff", "-m", message, "feature")
    merged = git(root, "rev-parse", "HEAD")
    git(root, "switch", "-q", "main")
    return reviewed, merged


def merged_as(root, merged, reviewed):
    """Tell the stand-in what GitHub would say of the pull request: merged as this commit, and holding the reviewed one."""
    tcs.stand_in(root, lambda held: held["changes"]["pull/1"].update(state="merged", merge_commit=merged, commits=[reviewed]))


def mirror(root, *words):
    code, out = tc.cli(root, "connect", "mirror", *words)
    return code, flat(out)


# ── LRV-1: from the commit that was reviewed to the merged pull request ─────────────

def test_AC_001_mirror_finds_the_merged_pull_request_from_the_commit_that_was_reviewed(tmp_path):
    root, line = waiting_at_g6(tmp_path, "late")
    approve(root, line)   # on the commit of the sample's other reviews
    code, out = mirror(root, "--reviewed", selftest.COMMIT, "--write")
    assert code == 0 and f"{selftest.COMMIT} was reviewed on pull/1, merged as {MERGED[:12]}" in out, out
    assert f"{SPEC} G6: approve - recorded" in out, out
    assert yaml.safe_load(tbw.g6(root).read_text(encoding="utf-8"))["commit"] == selftest.COMMIT, "the commit the review is on"

    still_open, line = waiting_at_g6(tmp_path, "open", state="open", merge_commit="")
    approve(still_open, line)
    code, out = mirror(still_open, "--reviewed", selftest.COMMIT, "--write")
    assert code == 0 and f"no merged pull request holds {selftest.COMMIT}" in out and not tbw.g6(still_open).exists(), out

    two, line = waiting_at_g6(tmp_path, "two")
    approve(two, line)
    tcs.stand_in(two, lambda held: held["changes"].update({"pull/2": {"state": "merged", "merge_commit": "e" * 40, "commits": [selftest.COMMIT],
                                                                      "authors": ["carol"], "reviews": []}}))
    code, out = mirror(two, "--reviewed", selftest.COMMIT, "--write")
    assert code == 2 and "pull/1" in out and "pull/2" in out and not tbw.g6(two).exists(), out

    alone, line = waiting_at_g6(tmp_path, "alone")
    approve(alone, line)
    for extra in (("--merged", MERGED), ("--change", "pull/1"), ("--commit", selftest.COMMIT)):
        code, out = mirror(alone, "--reviewed", selftest.COMMIT, *extra, "--write")
        assert code == 2 and "--reviewed <commit> alone" in out and not tbw.g6(alone).exists(), (extra, out)


# ── LRV-2: the merge has to be in the history of what is checked out ───────────────

def test_AC_002_nothing_is_mirrored_where_the_merge_is_not_in_the_history_of_the_commit_checked_out(tmp_path):
    root, line = waiting_at_g6(tmp_path, "elsewhere")
    reviewed, merged = merged_repository(root, onto="release")   # merged into another branch: `main` does not hold the merge
    merged_as(root, merged, reviewed)
    approve(root, line, commit=reviewed)
    code, out = mirror(root, "--reviewed", reviewed, "--write")
    assert code == 0 and f"pull/1 was merged as {merged[:12]}, which is not in the history of the commit checked out here" in out, out
    assert "nothing is mirrored" in out and "recorded" not in out and not tbw.g6(root).exists(), out

    git(root, "switch", "-q", "release")   # the same question where the merge is checked out: it is the history that decides
    code, out = mirror(root, "--reviewed", reviewed, "--write")
    assert code == 0 and f"{SPEC} G6: approve - recorded" in out, out
    assert yaml.safe_load(tbw.g6(root).read_text(encoding="utf-8"))["commit"] == reviewed


# ── LRV-3: a line in the message of the merge commit ─────────────────────────────

def test_AC_003_a_line_in_the_message_of_the_merge_commit_is_named_and_not_taken(tmp_path):
    root, line = waiting_at_g6(tmp_path, "message")
    reviewed, merged = merged_repository(root, f"Merge pull request #1 from demo/feature\n\n{line}\n")
    merged_as(root, merged, reviewed)
    row = f"{SPEC} G6: approve - not recorded: the line is in the message of the merge commit {merged[:12]}"
    for how, commit in (("--merged", merged), ("--reviewed", reviewed)):
        code, out = mirror(root, how, commit, "--write")
        assert code == 0 and row in out, (how, out)
        assert "a line counts only in the text of a person's approving review" in out and "Approve pull/1 with it" in out, (how, out)
        assert not tbw.g6(root).exists(), f"{how}: nothing is taken from the message"
    # git is asked for the message of a commit by its id and by nothing else: a name or an option gives no line
    assert tc.pipeline.message_lines(tc.ctx(root), merged) == [("G6", "approve", line.split()[-1])]
    for word in ("HEAD", "main", "--all", ""):
        assert tc.pipeline.message_lines(tc.ctx(root), word) == [], word

    approve(root, line, commit=reviewed)   # the same line, now where it counts
    code, out = mirror(root, "--merged", merged, "--write")
    assert code == 0 and f"{SPEC} G6: approve - recorded" in out and "message of the merge commit" not in out, out
    assert yaml.safe_load(tbw.g6(root).read_text(encoding="utf-8"))["commit"] == reviewed

    other, line = waiting_at_g6(tmp_path, "other-evidence")
    stale = line[:-4] + ("0000" if not line.endswith("0000") else "1111")
    reviewed, merged = merged_repository(other, f"Merge pull request #1 from demo/feature\n\n{stale}\n")
    merged_as(other, merged, reviewed)
    code, out = mirror(other, "--merged", merged, "--write")
    assert code == 0 and f"{SPEC} G6:" not in out and "message of the merge commit" not in out and not tbw.g6(other).exists(), out

    back, line = waiting_at_g6(tmp_path, "sent-back")
    reviewed, merged = merged_repository(back, "Merge pull request #1 from demo/feature\n\n" + line.replace(" approve ", " reject "))
    merged_as(back, merged, reviewed)
    code, out = mirror(back, "--merged", merged, "--write")
    assert code == 0 and f"{SPEC} G6: reject - not recorded: the line is in the message of the merge commit {merged[:12]}" in out, out
    assert "a person's review that requests changes" in out and "Send pull/1 back with it" in out and "approving review" not in out, out
    assert not tbw.g6(back).exists()


# ── LRV-4: the run's page ───────────────────────────────────────────────────────

def test_AC_004_the_summary_file_gets_what_the_command_says_about_each_gate(tmp_path):
    root, line = waiting_at_g6(tmp_path, "page")
    approve(root, line)
    page = tmp_path / "page.md"
    page.write_text("## Checks\n\nwhat an earlier step wrote\n", encoding="utf-8", newline="\n")
    code, out = mirror(root, "--merged", MERGED, "--write", "--summary", str(page))
    assert code == 0 and f"{SPEC} G6: approve - recorded" in out, out
    assert page.read_text(encoding="utf-8") == ("## Checks\n\nwhat an earlier step wrote\n"
                                                f"## Mirroring the reviews of pull/1\n\n- {SPEC} G6: approve - recorded\n\n")

    quiet, _ = waiting_at_g6(tmp_path, "quiet")   # no review states G6: the command has no row
    kept, absent = tmp_path / "kept.md", tmp_path / "absent.md"
    kept.write_text("## Checks\n", encoding="utf-8", newline="\n")
    for target in (kept, absent):
        code, out = mirror(quiet, "--merged", MERGED, "--write", "--summary", str(target))
        assert code == 0 and "no review on this change carries an approval line" in out, out
    assert kept.read_text(encoding="utf-8") == "## Checks\n" and not absent.exists()

    stuck, line = waiting_at_g6(tmp_path, "stuck")
    approve(stuck, line)
    folder = tmp_path / "a-folder"
    folder.mkdir()
    code, out = mirror(stuck, "--merged", MERGED, "--write", "--summary", str(folder))
    assert code == 0 and f"the summary could not be written to {folder}" in out and f"{SPEC} G6: approve - recorded" in out, out
    assert tbw.g6(stuck).exists(), "what was recorded stands"


# ── LRV-5: the job ───────────────────────────────────────────────────────────────

def value(expression, context):
    """What an expression of the job gives, for the part of GitHub's expression language the job uses: names with dots
    and `[0]`, 'strings', null, ==, && and || with the value of the side that decides, and parentheses. Anything else
    stops the test, so a condition that grows past this is noticed."""
    tokens = re.findall(r"\(|\)|&&|\|\||==|'[^']*'|[A-Za-z_][\w.]*(?:\[\d+\])?", expression)
    assert "".join(tokens) == "".join(expression.split()), "the expression holds something this test cannot read"
    at = 0

    def peek():
        return tokens[at] if at < len(tokens) else None

    def take():
        nonlocal at
        at += 1
        return tokens[at - 1]

    def one():
        token = take()
        if token == "(":
            found = either()
            assert take() == ")"
            return found
        if token.startswith("'"):
            return token[1:-1]
        if token == "null":
            return None
        name, _, index = token.partition("[")
        found = context
        for part in name.split("."):
            found = found.get(part) if isinstance(found, dict) else None
        if index:
            found = found[int(index[:-1])] if isinstance(found, list) and len(found) > int(index[:-1]) else None
        return found

    def same():
        left = one()
        if peek() != "==":
            return left
        take()
        right = one()
        if isinstance(left, str) and isinstance(right, str):
            return left.lower() == right.lower()   # GitHub ignores case when it compares strings
        assert left is None or right is None, "this test compares strings with strings, and anything with null"
        return left is right

    def both():
        found = same()
        while peek() == "&&":
            take()
            right = same()
            found = right if found else found
        return found

    def either():
        found = both()
        while peek() == "||":
            take()
            right = both()
            found = found if found else right
        return found

    found = either()
    assert at == len(tokens)
    return found


def event(kind, variable="after-merge", name="workflow_run", **run):
    """What the connect workflow is told when a run of the checks has ended, in the fields the job reads."""
    told = {"event": kind, "head_branch": "main" if kind == "push" else "sdd/020-a-change", "head_sha": "d" * 40, "id": 4626,
            "head_repository": {"full_name": "owner/project"}, "pull_requests": [], **run}
    return {"github": {"event_name": name, "repository": "owner/project",
                       "event": {"workflow_run": told, "repository": {"default_branch": "main"}}},
            "vars": {"AGENTIC_MIRROR": variable} if variable is not None else {}}


def inside(text):
    assert text.startswith("${{") and text.endswith("}}"), text
    return text[3:-2]


def test_AC_005_the_job_starts_after_a_push_and_after_a_review_that_lists_no_pull_request(tmp_path):
    text = CONNECT_FLOW.read_text(encoding="utf-8")
    job = yaml.safe_load(text)["jobs"]["mirror-after-merge"]

    def starts(*args, **kwargs):
        return bool(value(job["if"], event(*args, **kwargs)))

    assert starts("push") and starts("pull_request_review")
    assert not starts("pull_request_review", pull_requests=[{"number": 7}]), "the event lists a pull request: that one is still open"
    assert not starts("pull_request_review", head_repository={"full_name": "someone/project"}), "a review on a pull request from a fork"
    assert not starts("push", head_branch="feature") and not starts("pull_request") and not starts("workflow_dispatch")
    for kind in ("push", "pull_request_review"):
        assert not starts(kind, variable="true") and not starts(kind, variable=None), f"{kind}: only where AGENTIC_MIRROR is after-merge"
        assert not starts(kind, name="schedule"), kind
    for words in ("vars.AGENTIC_MIRROR == 'after-merge'", "github.event.workflow_run.head_repository.full_name == github.repository",
                  "github.event.workflow_run.event == 'push'", "github.event.workflow_run.head_branch == github.event.repository.default_branch",
                  "github.event.workflow_run.event == 'pull_request_review'", "github.event.workflow_run.pull_requests[0] == null"):
        assert words in flat(job["if"]), words

    # what is checked out, and which of the two commits the script is given
    checkout = next(step for step in job["steps"] if str(step.get("uses", "")).startswith("actions/checkout@"))
    assert checkout["with"]["fetch-depth"] == 0
    pushed, review = event("push", head_sha="a" * 40), event("pull_request_review", head_sha="b" * 40)
    assert value(inside(checkout["with"]["ref"]), pushed) == "a" * 40, "after a push: the commit of that push"
    assert value(inside(checkout["with"]["ref"]), review) == "main", "after a review: the default branch, never the commit that was reviewed"
    env = job["env"]
    assert (value(inside(env["MERGED"]), pushed), value(inside(env["REVIEWED"]), pushed)) == ("a" * 40, "")
    assert (value(inside(env["MERGED"]), review), value(inside(env["REVIEWED"]), review)) == ("", "b" * 40)
    assert inside(env["CHECKS_RUN"]).strip() == "github.event.workflow_run.id"

    script = "\n".join(step.get("run", "") for step in job["steps"])
    assert not re.search(r"git[^\n]*REVIEWED", script), "git is never given the commit that was reviewed"
    assert re.findall(r"git (?:switch|checkout)[^\n]*", script) == ['git switch -c "$RECORDS"'], "and the one branch made is the records' own"
    assert 'connect mirror --merged "$MERGED"' in script and 'connect mirror --reviewed "$REVIEWED"' in script
    assert all('--summary "$GITHUB_STEP_SUMMARY"' in row for row in script.splitlines() if "connect mirror --" in row)
    assert 'RECORDS="agentic/records-${REVIEWED:0:12}-review-${CHECKS_RUN}"' in script
    asked = next(row for row in script.splitlines() if "gh api " in row)
    for words in ('"repos/$GITHUB_REPOSITORY/pulls?state=open&per_page=100"', "--paginate", '.head.ref | startswith("agentic/records-")',
                  ".head.repo.full_name == .base.repo.full_name"):
        assert words in asked, words

    assert job["permissions"] == {"contents": "write", "pull-requests": "write"}
    assert "secrets." not in json.dumps(job), "no secret"
    root = tmp_path / "flow"
    root.mkdir()
    selftest.build_sample(root)
    (root / ".github/workflows/agentic-connect.yml").write_text(text, encoding="utf-8")
    result = core.run_check("CK-PIPELINE-SECRETS", selftest.context(root))
    assert not [f for f in result.findings if "agentic-connect.yml" in str(f.path)], tbw.msgs(result)


FAKE_GH = """#!/bin/sh
# A stand-in for gh. $PRS: the branches of the pull requests it has opened, one a line. $WAITING: the numbers it gives
# when it is asked for the open pull requests of records, one a line. $GH_CALLS: what it was asked, one call a line.
echo "$*" >> "$GH_CALLS"
head=""; prev=""
for word in "$@"; do [ "$prev" = "--head" ] && head="$word"; prev="$word"; done
case "$1 $2" in
  "pr list") grep -qx "$head" "$PRS" 2>/dev/null && echo 1; exit 0 ;;
  "pr create") echo "$head" >> "$PRS"; echo "https://example.invalid/pull/1" ;;
  api\\ repos/*) [ -n "$FAIL_API" ] && { echo "gh: could not reach GitHub" >&2; exit 1; }; cat "$WAITING" 2>/dev/null; exit 0 ;;
  *) echo "the stand-in for gh was asked: $*" >&2; exit 3 ;;
esac
"""
FAKE_KIT = """#!/bin/sh
# A stand-in for the kit's mirror: it notes how it was called and, unless $NOTHING is set, writes records whose text
# differs on every run, as a real record's audit head does.
echo "$*" >> "$KIT_CALLS"
[ -n "$NOTHING" ] && exit 0
mkdir -p .specify/agentic/decisions/001-demo .specify/agentic/audit
echo "written: $(date +%s%N) $$" > .specify/agentic/decisions/001-demo/G1.yml
echo "{}" >> .specify/agentic/audit/001-demo.jsonl
"""
REVIEWED = "d41849c" + "0" * 33   # a commit that no repository of this test holds: the job never asks git for it


@pytest.mark.skipif(sys.platform == "win32" or shutil.which("bash") is None,
                    reason="the job runs on Ubuntu; its script is run here with bash, a stand-in for gh and a local repository")
def test_AC_005_after_a_review_the_jobs_script_mirrors_from_the_head_of_the_default_branch(tmp_path):
    flow = yaml.safe_load(CONNECT_FLOW.read_text(encoding="utf-8"))
    step = next(s for s in flow["jobs"]["mirror-after-merge"]["steps"] if str(s.get("name", "")).startswith("Mirror the reviews"))
    script = tmp_path / "step.sh"
    script.write_text(step["run"], encoding="utf-8", newline="\n")
    tools_dir = tmp_path / "bin"
    tools_dir.mkdir()
    for name, text in (("gh", FAKE_GH), ("python", FAKE_KIT)):
        (tools_dir / name).write_text(text, encoding="utf-8", newline="\n")
        (tools_dir / name).chmod(0o755)

    def repository(name):
        """A remote whose default branch has two commits. The remote, and the head of `main`."""
        origin, seed = tmp_path / f"{name}.git", tmp_path / f"{name}-seed"
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        git(origin, "symbolic-ref", "HEAD", "refs/heads/main")   # the default branch, which a clone checks out
        seed.mkdir()
        git(seed, "init", "-q")
        for words in ("a change\n", "a change, and its merge\n"):
            (seed / "README.md").write_text(words, encoding="utf-8")
            git(seed, "add", "-A")
            git(seed, "commit", "-qm", words.strip())
        git(seed, "push", "-q", str(origin), "HEAD:refs/heads/main")
        return origin, git(seed, "rev-parse", "HEAD")

    def run(origin, name, merged="", reviewed="", waiting="", nothing=False, fail_api=False):
        """One run of the job's step, in a checkout of its own, as each run of a job has. What it did, and where to read it."""
        clone, notes = tmp_path / f"{name}-run", tmp_path / f"{origin.stem}-notes"
        notes.mkdir(exist_ok=True)
        git(tmp_path, "clone", "-q", str(origin), str(clone))   # after a review: the default branch, as the checkout step asks
        if merged:
            git(clone, "checkout", "-q", "--detach", merged)     # after a push: the commit of that push
        (notes / "waiting").write_text(waiting, encoding="utf-8", newline="\n")
        env = {**os.environ, "PATH": f"{tools_dir}{os.pathsep}{os.environ.get('PATH', '')}", "GH_TOKEN": "a stand-in", "BASE": "main",
               "MERGED": merged, "REVIEWED": reviewed, "CHECKS_RUN": "4626", "GITHUB_REPOSITORY": "owner/project",
               "GITHUB_STEP_SUMMARY": str(notes / "summary.md"), "PRS": str(notes / "prs"), "WAITING": str(notes / "waiting"),
               "GH_CALLS": str(notes / "gh-calls"), "KIT_CALLS": str(notes / "kit-calls"),
               "NOTHING": "1" if nothing else "", "FAIL_API": "1" if fail_api else ""}
        done = subprocess.run(["bash", "-e", str(script)], cwd=clone, env=env, capture_output=True, text=True)
        return done, notes

    def lines(path):
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def branches(origin):
        return git(origin, "for-each-ref", "--format=%(refname)", "refs/heads/agentic").splitlines()

    # a review after the merge: the kit is asked from the head of the default branch, and the records get a branch and a pull request
    origin, head = repository("late")
    branch = f"agentic/records-{REVIEWED[:12]}-review-4626"
    done, notes = run(origin, "late-1", reviewed=REVIEWED)
    assert done.returncode == 0, done.stdout + done.stderr
    assert branches(origin) == [f"refs/heads/{branch}"] and lines(notes / "prs") == [branch]
    pushed = git(origin, "rev-parse", f"refs/heads/{branch}")
    assert git(origin, "rev-parse", f"{pushed}^") == head, "the records are committed onto the head of the default branch"
    asked = lines(notes / "kit-calls")
    assert len(asked) == 1 and f"connect mirror --reviewed {REVIEWED} --base-ref origin/main --write --summary {notes / 'summary.md'}" in asked[0], asked
    assert "--merged" not in asked[0]
    listed = [row for row in lines(notes / "gh-calls") if row.startswith("api ")]
    assert len(listed) == 1 and listed[0].startswith("api repos/owner/project/pulls?state=open&per_page=100 --paginate --jq "), listed

    # the same job run a second time (PRV-9): the branch is kept, the kit is not asked again, and no second pull request is opened
    done, notes = run(origin, "late-2", reviewed=REVIEWED)
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(origin, "rev-parse", f"refs/heads/{branch}") == pushed and lines(notes / "prs") == [branch] and len(lines(notes / "kit-calls")) == 1

    # a pull request of records is still open: nothing is written, and the kit is not asked
    origin, _ = repository("waiting")
    done, notes = run(origin, "waiting-1", reviewed=REVIEWED, waiting="91\n88\n")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "pull request #91 holds records that are not merged yet" in done.stdout and "run this job again" in done.stdout, done.stdout
    assert not branches(origin) and not lines(notes / "prs") and not lines(notes / "kit-calls")

    # GitHub cannot be asked for the open pull requests: the job stops, and nothing is pushed
    origin, _ = repository("unasked")
    done, notes = run(origin, "unasked-1", reviewed=REVIEWED, fail_api=True)
    assert done.returncode != 0 and not branches(origin) and not lines(notes / "prs") and not lines(notes / "kit-calls"), done.stdout + done.stderr

    # the kit found nothing to record: no branch and no pull request
    origin, _ = repository("nothing")
    done, notes = run(origin, "nothing-1", reviewed=REVIEWED, nothing=True)
    assert done.returncode == 0 and "nothing to record" in done.stdout, done.stdout + done.stderr
    assert not branches(origin) and not lines(notes / "prs") and len(lines(notes / "kit-calls")) == 1

    # after a push the job does what it did (BWR-6), and now passes the summary file too
    origin, head = repository("pushed")
    done, notes = run(origin, "pushed-1", merged=head)
    assert done.returncode == 0, done.stdout + done.stderr
    assert branches(origin) == [f"refs/heads/agentic/records-{head[:12]}"] and lines(notes / "prs") == [f"agentic/records-{head[:12]}"]
    asked = lines(notes / "kit-calls")
    assert len(asked) == 1 and f"connect mirror --merged {head} --base-ref origin/main --write --summary {notes / 'summary.md'}" in asked[0], asked
    assert not [row for row in lines(notes / "gh-calls") if row.startswith("api ")], "the open pull requests are asked for after a review only"


# ── LRV-6: the documents ─────────────────────────────────────────────────────────

def test_AC_006_the_documents_say_what_to_do_where_a_pull_request_was_merged_before_its_review():
    def read(rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    readme = flat(read("extensions/agentic-connect/README.md"))
    opening = flat(re.sub(r"(?m)^#", "", read("extensions/agentic-connect/ci/github-actions.yml").split("\nname: agentic-connect", 1)[0]))
    for name, text in (("the connect README", readme), ("docs/install.md", flat(read("docs/install.md"))),
                       ("the opening comment of ci/github-actions.yml", opening)):
        said = text.lower()
        assert "merged before its review" in said and "approve it with the lines after the merge" in said, name
        assert "again by hand" in said and "from a fork" in said and "pull request of records is still open" in said, name

    limits = flat(read("docs/limits.md"))
    assert "The part of the job that runs after a review has not run on GitHub" in limits
    assert "does not start after a review on a pull request from a fork" in limits
    for gone in ("Neither way has run on GitHub", "None of them has run on GitHub", "Its jobs mirror and mirror-after-merge have not",
                 "The job's script has run with a stand-in for `gh` and a local repository, and not on GitHub"):
        assert gone not in limits, gone
    assert "The job `mirror-after-merge` ran on 2026-11-29" in readme and "The mirror job has not run" not in readme
    row = next(line for line in read("docs/design/both-ways-to-record.md").splitlines() if line.startswith("| BWR-6 |"))
    assert "late-review.md" in row and "LRV-5" in row


# ── LRV-7 to LRV-10: a line in a review that does not count ───────────────────────

def carried(root, gate, digest):
    """What the kit reads from the reviews of the sample's pull request, for one gate."""
    return stated_reviews(tc.ctx(root), SPEC, gate, "pull/1", digest, any_role=False)


def review(root, rid, who, state, text, **more):
    tc._review(root, id=rid, reviewer=who, state=state, body="Read.\n" + text, **more)


def waiting_at_g5(tmp_path, name):
    """The sample with G5 open again, which needs more than one role and more than one person. The project, G5's line,
    and the roles it needs."""
    root = tbw.sample(tmp_path, name)
    assert tc.cli(root, "brief", "--spec", SPEC, "--gate", "G5", "--write")[0] == 0
    c = tc.ctx(root)
    digest = core.evidence_hash(c.src, SPEC, "G5", _evidence_files(c, SPEC, "G5", None))
    return root, core.approval_line("G5", "approve", digest), carried(root, "G5", digest)["needed"]


def test_AC_007_a_review_that_only_carries_the_line_is_told_apart_and_states_nothing(tmp_path):
    for state in ("COMMENTED", "DISMISSED", "CHANGES_REQUESTED"):
        root, line = waiting_at_g6(tmp_path, f"only-{state.lower()}")
        review(root, "95", "bob", state, line)
        found = carried(root, "G6", line.split()[-1])
        assert [(r.id, r.state, decision) for r, decision in found["elsewhere"]] == [("95", state, "approve")], state
        assert not found["stated"] and not found["approvals"] and found["decision"] is None and found["missing"], state

    root, line = waiting_at_g6(tmp_path, "not-listed")
    review(root, "96", "mallory", "COMMENTED", line)               # holds none of the gate's roles
    review(root, "97", "bob", "COMMENTED", line, type="Bot")       # not a person's account
    review(root, "98", "bob", "COMMENTED", line[:-4] + ("0000" if not line.endswith("0000") else "1111"))   # other evidence
    assert carried(root, "G6", line.split()[-1])["elsewhere"] == []

    root, line = waiting_at_g6(tmp_path, "approving")
    review(root, "94", "bob", "COMMENTED", line)                   # an earlier comment by the person whose approval follows
    review(root, "99", "bob", "APPROVED", line)
    found = carried(root, "G6", line.split()[-1])
    assert [r.id for r, _ in found["stated"]] == ["99"] and not found["missing"]
    assert found["elsewhere"] == [], "the role is covered, so the comment would add nothing in any state"

    root, line = waiting_at_g6(tmp_path, "twice")
    review(root, "95", "bob", "COMMENTED", line + "\n" + line.replace(" approve ", " approve-with-conditions "))
    assert [r.id for r, _ in carried(root, "G6", line.split()[-1])["elsewhere"]] == ["95"], "a review is listed once"

    # a review in the state its own line asks for is never listed, whatever else is there: here someone with no role
    # sends the gate back, so no role is covered, and the approval of the role's holder is a statement, not a stray line
    root, line = waiting_at_g6(tmp_path, "sent-back-by-another")
    review(root, "93", "mallory", "CHANGES_REQUESTED", line.replace(" approve ", " reject "))
    review(root, "99", "bob", "APPROVED", line)
    found = carried(root, "G6", line.split()[-1])
    assert found["decision"] == "reject" and found["missing"] and found["elsewhere"] == [], found


def test_AC_008_record_names_a_review_that_carries_the_line_where_it_does_not_count(tmp_path):
    def record(root, gate="G6"):
        code, out = tc.cli(root, "record", "--spec", SPEC, "--gate", gate, "--change", "pull/1")
        return code, flat(out)

    root, line = waiting_at_g6(tmp_path, "comment")
    review(root, "95", "bob", "COMMENTED", line)
    code, out = record(root)
    assert code == 2 and "review 95 by bob carries the line, and its state is COMMENTED, not APPROVED" in out, out
    assert "A line counts only in an approving review" in out and "bob submits it again in an approving review of pull/1" in out, out
    assert "GitHub lets nobody approve a pull request they opened" in out and "agentic-open-pull-request" in out, out
    assert "Nothing was recorded." in out and not tbw.g6(root).exists(), out

    root, line = waiting_at_g6(tmp_path, "dismissed")
    review(root, "95", "bob", "DISMISSED", line)
    code, out = record(root)
    assert code == 2 and "review 95 by bob carries the line, and its state is DISMISSED, not APPROVED" in out, out
    assert "bob approves again with the same line" in out and "opened" not in out and not tbw.g6(root).exists(), out

    root, line = waiting_at_g6(tmp_path, "sent-back-in-an-approval")
    review(root, "95", "bob", "APPROVED", line.replace(" approve ", " reject "))
    code, out = record(root)
    assert code == 2 and "review 95 by bob carries the line, and its state is APPROVED, not CHANGES_REQUESTED" in out, out
    assert "counts only in a review that requests changes" in out and "GitHub" not in out and not tbw.g6(root).exists(), out

    root, line, needed = waiting_at_g5(tmp_path, "two-roles")
    assert len(needed) > 1, needed
    review(root, "96", "alice", "APPROVED", line)
    review(root, "97", "bob", "COMMENTED", line)
    still = carried(root, "G5", line.split()[-1])["missing"]
    assert len(still) == 1, still
    record_file = root / core.KIT_DIR / f"decisions/{SPEC}/G5.yml"
    before = record_file.read_bytes()
    code, out = record(root, "G5")
    assert code == 2 and f"G5 still needs each of: {still[0]}" in out, out
    assert "review 97 by bob carries the line, and its state is COMMENTED, not APPROVED" in out and record_file.read_bytes() == before, out


def test_AC_009_mirror_names_a_review_that_carries_the_line_where_it_does_not_count(tmp_path):
    root, line = waiting_at_g6(tmp_path, "comment")
    review(root, "95", "bob", "COMMENTED", line)
    page = tmp_path / "page.md"
    code, out = mirror(root, "--change", "pull/1", "--write", "--summary", str(page))
    row = f"{SPEC} G6: approve - not recorded: review 95 by bob carries the line, and its state is COMMENTED, not APPROVED"
    assert code == 0 and row in out and "bob submits it again in an approving review of pull/1" in out, out
    assert "GitHub lets nobody approve a pull request they opened" in out and not tbw.g6(root).exists(), out
    assert row in flat(page.read_text(encoding="utf-8")) and "## Mirroring the reviews of pull/1" in page.read_text(encoding="utf-8")

    review(root, "96", "bob", "DISMISSED", line)   # a second one, later: the row is about the last
    code, out = mirror(root, "--change", "pull/1", "--write")
    assert code == 0 and f"{SPEC} G6: approve - not recorded: review 96 by bob carries the line, and its state is DISMISSED" in out, out
    assert "bob approves again with the same line" in out and "1 earlier review carries it" in out and not tbw.g6(root).exists(), out

    both, line = waiting_at_g6(tmp_path, "message-and-comment")
    reviewed, merged = merged_repository(both, f"Merge pull request #1 from demo/feature\n\n{line}\n")
    merged_as(both, merged, reviewed)
    review(both, "95", "bob", "COMMENTED", line, commit=reviewed)
    code, out = mirror(both, "--merged", merged, "--write")
    assert code == 0 and f"{SPEC} G6: approve - not recorded: review 95 by bob carries the line" in out, out
    assert "message of the merge commit" not in out and not tbw.g6(both).exists(), out

    two, line, needed = waiting_at_g5(tmp_path, "two-roles")
    review(two, "96", "alice", "APPROVED", line)
    review(two, "97", "bob", "COMMENTED", line)
    still = carried(two, "G5", line.split()[-1])["missing"]
    code, out = mirror(two, "--change", "pull/1", "--write")
    assert code == 0 and f"{SPEC} G5: approve - waiting for {still[0]}. review 97 by bob carries the line, and its state is COMMENTED" in out, out

    flow = yaml.safe_load(CONNECT_FLOW.read_text(encoding="utf-8"))
    onto = "\n".join(step.get("run", "") for step in flow["jobs"]["mirror"]["steps"])
    assert "connect mirror" in onto and '--summary "$GITHUB_STEP_SUMMARY"' in onto, "the job that mirrors onto the pull request"


def test_AC_010_the_documents_say_that_a_comment_records_nothing():
    install = flat((ROOT / "docs/install.md").read_text(encoding="utf-8"))
    assert "A review that is a comment records nothing" in install, "docs/install.md"
    assert "the author of a pull request cannot approve it" in install and "agentic-open-pull-request" in install, "docs/install.md"
    limits = flat((ROOT / "docs/limits.md").read_text(encoding="utf-8"))
    assert "A line in a comment on the pull request or in its description is not named" in limits
    assert "does not know who opened a pull request" in limits
    assert "in a review that is not in the state its decision asks for is not reported" not in limits, "what LRV-7 changed"
    readme = flat((ROOT / "extensions/agentic-connect/README.md").read_text(encoding="utf-8"))
    assert "the second approval has not" not in limits and "pull request 93" in limits and "pull request 93" in readme
    both = flat((ROOT / "docs/design/both-ways-to-record.md").read_text(encoding="utf-8"))
    assert "a second approval on its pull request 93" in both
