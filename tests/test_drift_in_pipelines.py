"""The drift check runs in the pipelines the kit ships (DRF-1 to DRF-5, docs/design/drift-in-pipelines.md).

Each test is named after the acceptance criterion it proves. AC-001 and AC-002 take the script of the push step out
of the workflow that `init` copies into a project and run it with bash, in a git repository made of the self-test's
sample, with the kit itself as the program it calls. AC-004 runs the check scripts of the Azure Pipelines and GitLab
CI files the same way, with a stand-in for `python` that writes down what it was called with. Those tests are skipped
on Windows, where none of the three pipelines runs these scripts, and where bash or git is missing.

No test reaches the network, and none of this is a run of the pipeline in its own system.
Run: python -m pytest tests/test_drift_in_pipelines.py -q
"""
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
sys.path.insert(0, str(ROOT / "tests"))

from agentic_kit import selftest  # noqa: E402

import test_install_walk as walk  # noqa: E402  (which bash to use)

CHECKS = ROOT / "extensions" / "agentic" / "ci" / "agentic-checks.yml"
CONNECT = ROOT / "extensions" / "agentic-connect" / "ci"
ZEROS = "0" * 40
BASH = walk.bash_program()
CODE = "src/demo/greet.py"     # under the paths of the sample's spec, which passed G5
SPEC = "specs/001-demo/spec.md"
SKIPPED = "skipped: no list of changed files was given"

runs_scripts = pytest.mark.skipif(os.name == "nt" or BASH is None or shutil.which("git") is None,
                                  reason="the pipelines run these scripts on Linux, with bash and git; here one of the three is missing")


def git(root: Path, *words: str) -> str:
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *words],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert done.returncode == 0, f"git {' '.join(words)}: {done.stderr}"
    return done.stdout.strip()


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def push_step() -> dict:
    """The step of the shipped workflow that runs on a push to the default branch."""
    steps = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))["jobs"]["agentic-checks"]["steps"]
    found = [step for step in steps if str(step.get("if", "")).replace(" ", "") == "github.event_name=='push'"]
    assert len(found) == 1, "one step runs on a push"
    return found[0]


def before_name(step: dict) -> str:
    """The name under which the step's environment holds the commit before the push."""
    names = [name for name, value in (step.get("env") or {}).items() if "github.event.before" in str(value)]
    assert len(names) == 1, "the commit before the push reaches the step through its environment (DRF-3)"
    return names[0]


def program(folder: Path, body: str) -> Path:
    """A folder to put first on the path, holding one program named `python`."""
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "python"
    file.write_text(body, encoding="utf-8", newline="\n")
    file.chmod(0o755)
    return folder


def environment(first: Path, **more: str) -> dict:
    keep = {name: value for name, value in os.environ.items() if not name.startswith(("CI_", "GITHUB_", "BUILD_"))}
    return {**keep, "PATH": f"{first}{os.pathsep}{os.environ['PATH']}", "GH_TOKEN": "", "GITHUB_TOKEN": "", **more}


@pytest.fixture()
def project(tmp_path):
    """The self-test's sample as a git repository with one commit, and the kit's code where the workflow looks for it."""
    root = tmp_path / "project"
    selftest.build_sample(root)
    shutil.copytree(ROOT / "extensions" / "agentic", root / ".specify" / "extensions" / "agentic", ignore=shutil.ignore_patterns("__pycache__"))
    (root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8", newline="\n")
    git(root, "init", "-q", "-b", "main")
    return root, commit(root, "the sample")


def run_push_step(root: Path, tmp_path: Path, before):
    """Run the step's script. `python` is the kit's own Python, after writing down the words it was called with."""
    step = push_step()
    kit = program(tmp_path / "bin", f'#!/bin/sh\nprintf \'%s\\n\' "$@" > "$CALLED_WITH"\nexec "{sys.executable}" "$@"\n')
    env = environment(kit, GH_CONFIG_DIR=str(tmp_path / "no-gh-sign-in"), RUNNER_TEMP=str(tmp_path), CALLED_WITH=str(tmp_path / "called-with.txt"))
    if before is not None:
        env[before_name(step)] = before
    done = subprocess.run([BASH, "-e", "-c", step["run"]], cwd=str(root), env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    done.words = (tmp_path / "called-with.txt").read_text(encoding="utf-8").splitlines()
    return done


def said_of(done, check: str) -> tuple[str, str]:
    """How `check` ended for one check, and the lines it printed under it."""
    lines = done.stdout.splitlines()
    at = [n for n, line in enumerate(lines) if re.match(rf"(ok|FAIL|NOT RUN)\s+{check}\s*$", line)]
    assert len(at) == 1, f"exit {done.returncode}\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}"
    under = []
    for line in lines[at[0] + 1:]:
        if re.match(r"(ok|FAIL|NOT RUN)\s+CK-", line):
            break
        under.append(line.strip())
    return lines[at[0]].split("CK-")[0].strip(), "\n".join(under)


# ── DRF-1: on a push, the step gives the kit the files that changed ────────────────

@runs_scripts
def test_AC_001_on_a_push_the_shipped_step_gives_check_the_changed_files_and_the_drift_check_judges_them(project, tmp_path):
    root, first = project

    with (root / CODE).open("a", encoding="utf-8") as file:
        file.write("\n# changed with no spec\n")
    commit(root, "code alone")
    done = run_push_step(root, tmp_path, first)
    assert done.words[1] == "check" and done.words[done.words.index("--base-ref") + 1] == first and "--changed-files" in done.words, done.words
    state, under = said_of(done, "CK-DRIFT-SPEC")
    assert state == "FAIL" and f"{CODE} belongs to approved spec 001-demo" in under, (state, under)

    with (root / SPEC).open("a", encoding="utf-8") as file:
        file.write("\nA note added with the code.\n")
    commit(root, "and its spec")
    state, under = said_of(run_push_step(root, tmp_path, first), "CK-DRIFT-SPEC")
    assert state == "ok" and SKIPPED not in under, (state, under)

    git(root, "reset", "-q", "--hard", first)      # a push of two commits: the list is of the whole push, not of its last commit
    with (root / CODE).open("a", encoding="utf-8") as file:
        file.write("\n# changed with no spec\n")
    commit(root, "code alone")
    (root / "NOTES.md").write_text("something else\n", encoding="utf-8")
    commit(root, "and then another file")
    state, under = said_of(run_push_step(root, tmp_path, first), "CK-DRIFT-SPEC")
    assert state == "FAIL" and f"{CODE} belongs to approved spec 001-demo" in under, (state, under)

    git(root, "reset", "-q", "--hard", first)
    (root / "src" / "elsewhere").mkdir()
    git(root, "mv", CODE, "src/elsewhere/greet.py")
    commit(root, "the file moved out of the spec's paths")
    state, under = said_of(run_push_step(root, tmp_path, first), "CK-DRIFT-SPEC")
    assert state == "FAIL" and f"{CODE} belongs to approved spec 001-demo" in under, (state, under)


# ── DRF-2: a first push has no commit before it ─────────────────────────────────────

@runs_scripts
@pytest.mark.parametrize("before", [ZEROS, "", None], ids=["forty zeros", "an empty value", "no value"])
def test_AC_002_on_a_first_push_the_step_gives_no_base_and_no_list(project, tmp_path, before):
    root, _ = project
    done = run_push_step(root, tmp_path, before)
    assert done.words[1:] == ["check"], done.words
    assert "not a tree object" not in done.stdout + done.stderr, done.stdout[-1500:]
    assert "bad revision" not in done.stdout + done.stderr and "unknown revision" not in done.stdout + done.stderr, done.stderr[-1500:]
    state, under = said_of(done, "CK-DRIFT-SPEC")
    assert state == "ok" and SKIPPED in under, (state, under)


# ── DRF-3: nothing is pasted into the command ──────────────────────────────────────

def test_AC_003_the_commit_before_the_push_reaches_the_step_through_the_environment():
    flow = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))
    for step in flow["jobs"]["agentic-checks"]["steps"]:
        assert "${{" not in str(step.get("run", "")), f"a value is pasted into the command of: {step.get('name')}"
    step = push_step()
    name = before_name(step)
    used = [line for line in step["run"].splitlines() if f"${name}" in line and not line.lstrip().startswith("#")]
    assert used and all(line.count(f"${name}") == line.count(f'"${name}"') for line in used), "and the command reads it from there, in quotes each time"


# ── DRF-4: the Azure Pipelines and GitLab CI files do the same ─────────────────────

RECORDER = '''#!/bin/sh
printf '%s\\n' "$@" > "$CALLED_WITH"
while [ $# -gt 0 ]; do
  if [ "$1" = "--changed-files" ]; then cp "$2" "$LIST_GIVEN"; fi
  shift
done
'''


@pytest.fixture()
def two_commits(tmp_path):
    """A repository with two commits on main and itself as its origin, and a stand-in for `python`."""
    root = tmp_path / "repository"
    (root / "src").mkdir(parents=True)
    (root / "src" / "a.py").write_text("a = 1\n", encoding="utf-8")
    (root / "docs.md").write_text("one\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    first = commit(root, "first")
    (root / "src" / "a.py").write_text("a = 2\n", encoding="utf-8")
    (root / "src" / "b c.py").write_text("b = 1\n", encoding="utf-8")
    (root / "src" / "año.py").write_text("c = 1\n", encoding="utf-8")   # git writes such a name in octal unless it is told not to
    second = commit(root, "second")
    git(root, "remote", "add", "origin", str(root))
    git(root, "fetch", "-q", "origin")
    env = environment(program(tmp_path / "bin", RECORDER), CALLED_WITH=str(tmp_path / "called-with.txt"), LIST_GIVEN=str(tmp_path / "list-given.txt"))
    return root, first, second, env, tmp_path


def called(shell: str, script: str, root: Path, env: dict, tmp: Path, **more: str):
    """Run one script block; give back the words the kit was called with and the list it was given, if any."""
    for name in ("called-with.txt", "list-given.txt"):
        (tmp / name).unlink(missing_ok=True)
    done = subprocess.run([shell, "-e", "-c", script], cwd=str(root), env={**env, **more}, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout[-800:]}\n{done.stderr[-800:]}"
    words = (tmp / "called-with.txt").read_text(encoding="utf-8").splitlines()
    given = (tmp / "list-given.txt").read_text(encoding="utf-8").splitlines() if (tmp / "list-given.txt").exists() else None
    return words, given


@runs_scripts
def test_AC_004_the_azure_and_gitlab_files_give_the_list_on_the_default_branch_and_none_on_a_request(two_commits):
    root, first, second, env, tmp = two_commits
    changed = ["src/a.py", "src/año.py", "src/b c.py"]

    steps = yaml.safe_load((CONNECT / "azure-pipelines.yml").read_text(encoding="utf-8"))["stages"][0]["jobs"][0]["steps"]
    azure = next(step["script"] for step in steps if "connect run" in str(step.get("script")))

    def as_azure(branch: str) -> str:   # Azure Pipelines puts its own values in before the shell sees the script
        text = azure.replace("$(Build.SourceBranch)", branch).replace("$(Build.SourceVersion)", second)
        return text.replace("$(Build.ArtifactStagingDirectory)", str(tmp))

    words, given = called(BASH, as_azure("refs/heads/main"), root, env, tmp)
    assert words[:2] == [".specify/extensions/agentic/scripts/agentic.py", "connect"] and "--changed-files" in words, words
    assert words[words.index("--base-ref") + 1] == "HEAD~1" and given == changed, (words, given)
    words, given = called(BASH, as_azure("refs/pull/7/merge"), root, env, tmp)
    assert "--changed-files" not in words and given is None and words[words.index("--base-ref") + 1] == "origin/main", words

    flow = yaml.safe_load((CONNECT / "gitlab-ci.yml").read_text(encoding="utf-8"))
    gitlab = next(block for block in flow["agentic-checks"]["script"] if "connect run" in block)
    shells = [BASH, *([shutil.which("sh")] if shutil.which("sh") else [])]   # GitLab takes bash where the image has it, and sh where not
    for shell in shells:
        words, given = called(shell, gitlab, root, env, tmp, CI_COMMIT_BEFORE_SHA=first, CI_COMMIT_SHA=second)
        assert "--changed-files" in words and words[words.index("--base-ref") + 1] == first and given == changed, (shell, words, given)
        words, given = called(shell, gitlab, root, env, tmp, CI_COMMIT_BEFORE_SHA=first, CI_COMMIT_SHA=second, CI_MERGE_REQUEST_TARGET_BRANCH_NAME="main")
        assert "--changed-files" not in words and given is None and words[words.index("--base-ref") + 1] == "origin/main", (shell, words)
        words, given = called(shell, gitlab, root, env, tmp, CI_COMMIT_BEFORE_SHA=ZEROS, CI_COMMIT_SHA=second)
        assert "--changed-files" not in words and "--base-ref" not in words and given is None, (shell, words)


# ── DRF-5: the documents ───────────────────────────────────────────────────────────

def test_AC_005_the_limits_say_what_runs_now_and_what_has_not_run_in_its_own_system():
    limits = (ROOT / "docs" / "limits.md").read_text(encoding="utf-8")
    assert "so there the check is skipped in every run" not in limits
    for words in ("give the kit the list of changed files", "None of the three files has run in its own system with these lines"):
        assert words in limits, words
    assert "agentic-checks.yml" in (ROOT / "docs" / "upgrade.md").read_text(encoding="utf-8")
    checks = (ROOT / "docs" / "design" / "checks.md").read_text(encoding="utf-8")
    row = next(line for line in checks.splitlines() if line.startswith("| CK-DRIFT-SPEC "))
    assert "--changed-files" in row, row
