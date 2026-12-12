"""macOS in the kit's pipeline (MAC-3, MAC-4, MAC-7 and MAC-8, docs/design/macos-job.md).

Each test is named after the acceptance criterion it proves. They read the pipeline file and the documents. Nothing of
the pipeline is run here, and the tests say nothing of macOS unless the pipeline's macOS job runs them there. AC-004,
AC-006 and AC-010 are met by runs on GitHub and not by tests. AC-001 and AC-002 held the workflow of its own, which
went with the change of 2026-12-12; AC-007 and AC-008 take their place.
Run: python -m pytest tests/test_macos_job.py -q
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

WORKFLOWS = ROOT / ".github" / "workflows"
PIPELINE = WORKFLOWS / "tests.yml"
MACOS_SECTION = "## Found by the first runs on macOS, 2026-12-08"


def flow(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def triggers(workflow: dict) -> dict:
    return workflow.get("on", workflow.get(True))   # YAML reads a bare `on` as the truth value


def commands(job: dict) -> list[str]:
    """What the job's steps run, in order, without the step that only prints versions."""
    return [str(step["run"]).strip() for step in job["steps"] if "run" in step and step.get("name") != "What is installed"]


def flat(rel: str) -> str:
    return " ".join((ROOT / rel).read_text(encoding="utf-8").split())


# ── MAC-7: a job of the pipeline, with the Windows job's steps, on a runner named by its version ─

def test_AC_007_the_pipeline_has_a_macos_job_that_runs_what_the_windows_job_runs():
    jobs = flow(PIPELINE)["jobs"]
    assert list(jobs) == ["tests", "windows", "macos"], list(jobs)
    job, windows = jobs["macos"], jobs["windows"]
    assert job["runs-on"] == "macos-26", "a version, not macos-latest, as for Linux and Windows"
    python = [step["with"]["python-version"] for step in job["steps"] if "setup-python" in str(step.get("uses"))]
    assert python == ["3.12"], python
    assert "strategy" not in job, "a job of its own, not a row of a matrix"

    assert commands(job) == commands(windows), "the install line and the four commands of the Windows job, in its order"
    assert len(commands(job)) == 5 and "pip install" in commands(job)[0], commands(job)
    after_install = [step for step in job["steps"] if "run" in step and "pip install" not in step["run"] and step.get("name") != "What is installed"]
    assert len(after_install) == 4 and all(step.get("if") == "${{ !cancelled() }}" for step in after_install), "each runs when an earlier one failed"
    limit = job.get("timeout-minutes")
    assert isinstance(limit, int) and 0 < limit <= 60, "a time limit"

    others = {step["uses"] for name in ("tests", "windows") for step in jobs[name]["steps"] if "uses" in step}
    uses = [step["uses"] for step in job["steps"] if "uses" in step]
    assert uses and set(uses) <= others, "every action is one the other jobs use, at the same commit"
    assert all(len(name.split("@")[1]) == 40 for name in uses), "and each is named by a commit"
    checkout = next(step for step in job["steps"] if "actions/checkout@" in str(step.get("uses")))
    assert checkout["with"] == {"persist-credentials": False}
    assert "permissions" not in job and "environment" not in job, "it may do what the pipeline lets every job do, and no more"


# ── MAC-4, MAC-7: the workflow of its own is gone, and the pipeline runs when it did ────────────

def test_AC_008_the_workflow_of_its_own_is_gone_and_the_pipeline_runs_when_it_did():
    assert not (WORKFLOWS / "tests-macos.yml").exists(), "macOS is a job of tests.yml; the workflow of its own goes (MAC-4)"
    for path in sorted(WORKFLOWS.glob("*.y*ml")):
        workflow = flow(path)
        assert "branches-ignore" not in str(triggers(workflow)), f"{path.name}: no workflow runs on every branch but main"
        on_macos = [name for name, job in workflow["jobs"].items() if "macos" in str(job.get("runs-on")).lower()]
        assert on_macos == (["macos"] if path.name == "tests.yml" else []), f"{path.name}: macOS runs in tests.yml, in one job"

    pipeline = flow(PIPELINE)
    assert triggers(pipeline) == {"pull_request": None, "push": {"branches": ["main"]}}, triggers(pipeline)
    assert pipeline["permissions"] == {"contents": "read"}
    raw = PIPELINE.read_text(encoding="utf-8")
    assert "secrets." not in raw and "pull_request_target" not in raw
    assert "docs/design/macos-job.md" in raw, "the file's own head says where the macOS job came from"


# ── MAC-8: the documents say what ran on macOS, and what did not ────────────────────────────────

def test_AC_009_the_documents_say_what_ran_on_macos_and_what_did_not():
    lines = (ROOT / "docs" / "limits.md").read_text(encoding="utf-8").splitlines()
    assert MACOS_SECTION in lines, "docs/limits.md has no section on macOS"
    after = lines[lines.index(MACOS_SECTION) + 1:]
    section = " ".join(" ".join(after[:next(n for n, line in enumerate(after) if line.startswith("## "))]).split())
    for words in ("48001782028", "48066564292", "`macos-26`", "arm64", "bash 3.2.57", "Spec Kit 1.4.3",
                  "Of the unit tests 917 passed and one failed", "918 unit tests passed and 2 were skipped",
                  "Since the change of 2026-12-12 the job is one of the pipeline's, in `tests.yml`",
                  "The tests added since had not run on macOS on 2026-12-12, when this was written",
                  "the pipeline's page on GitHub has it", "Nothing ran on an Intel Mac", "nothing with Spec Kit 1.5.0 on macOS",
                  "no person is on record as having installed the kit or run a command of it on a Mac of their own"):
        assert words in section, f"docs/limits.md, on macOS, does not say: {words}"

    limits, guide, readme = flat("docs/limits.md"), flat("docs/install.md"), flat("README.md")
    for words in ("On macOS the same runs in the kit's pipeline since the change of 2026-12-12", "under the system's own bash, version 3.2",
                  "it first ran on such a runner on 2026-12-08", "No person is on record as having followed this document on a Mac of their own",
                  "On 2026-12-12, when this was written, none of it had run on macOS"):
        assert words in guide, f"docs/install.md does not say: {words}"
    for words in ("Since the change of 2026-12-12 it has a macOS job as well", "`macos-26`", "docs/design/macos-first-run.md"):
        assert words in readme, f"README.md does not say: {words}"

    # What was true only until the job's next run carries its day.
    assert "None of it has run on macOS." not in guide, "docs/install.md still says, with no date, that nothing of the release ran on macOS"
    assert "Nothing of it ran on macOS." not in limits, "docs/limits.md still says, with no date, that nothing of the release ran on macOS"
    assert "Nothing of it ran on macOS before the pipeline got its macOS job, with the change of 2026-12-12" in limits


# ── MAC-3: the walk takes install.ps1 on Windows only ───────────────────────────────

def test_AC_003_off_windows_the_walk_takes_the_bash_script_alone_even_where_powershell_is_installed(monkeypatch):
    import test_install_walk as walk

    def which(name, *args, **kwargs):
        return f"/usr/bin/{name}" if name in ("pwsh", "powershell", "bash", "git", "specify") else None

    monkeypatch.setattr(walk.shutil, "which", which)
    monkeypatch.setattr(walk.os, "name", "posix")
    assert [name for name, _, _ in walk.installers()] == ["install.sh"]
    monkeypatch.setattr(walk.os, "name", "nt")
    monkeypatch.setattr(walk, "bash_program", lambda: "C:/Program Files/Git/bin/bash.exe")
    assert [name for name, _, _ in walk.installers()] == ["install.ps1", "install.ps1-windows-powershell", "install.sh"], \
        "on Windows its own first, once under each PowerShell (WIN-13), then bash"
