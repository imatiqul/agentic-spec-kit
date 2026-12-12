"""macOS: a job that finds out (MAC-1 to MAC-4, docs/design/macos-job.md).

Each test is named after the acceptance criterion it proves. They read the workflow file and compare it with the
Windows job of tests.yml; nothing of the workflow is run here, and nothing here has run on macOS. AC-004 is met by a
run on GitHub and not by a test.
Run: python -m pytest tests/test_macos_job.py -q
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

WORKFLOWS = ROOT / ".github" / "workflows"
MACOS = WORKFLOWS / "tests-macos.yml"


def flow(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def triggers(workflow: dict) -> dict:
    return workflow.get("on", workflow.get(True))   # YAML reads a bare `on` as the truth value


def commands(job: dict) -> list[str]:
    """What the job's steps run, in order, without the step that only prints versions."""
    return [str(step["run"]).strip() for step in job["steps"] if "run" in step and step.get("name") != "What is installed"]


# ── MAC-1: the same steps as the Windows job, on a macOS runner named by its version ─

def test_AC_001_the_macos_job_runs_what_the_windows_job_runs_on_a_runner_named_by_its_version():
    assert MACOS.is_file(), "there is no .github/workflows/tests-macos.yml"
    jobs = flow(MACOS)["jobs"]
    assert list(jobs) == ["macos"], "one job"
    job = jobs["macos"]
    assert job["runs-on"] == "macos-26", "a version, not macos-latest, as for Linux and Windows"
    python = [step["with"]["python-version"] for step in job["steps"] if "setup-python" in str(step.get("uses"))]
    assert python == ["3.12"], python

    windows = flow(WORKFLOWS / "tests.yml")["jobs"]["windows"]
    assert commands(job) == commands(windows), "the install line and the four commands of the Windows job, in its order"
    after_install = [step for step in job["steps"] if "run" in step and "pip install" not in step["run"] and step.get("name") != "What is installed"]
    assert len(after_install) == 4 and all(step.get("if") == "${{ !cancelled() }}" for step in after_install), "each runs when an earlier one failed"


# ── MAC-2: off the default branch, no secret, no write permission, pinned actions ───

def test_AC_002_the_workflow_stays_off_the_default_branch_and_can_only_read_the_repository():
    assert MACOS.is_file(), "there is no .github/workflows/tests-macos.yml"
    text = MACOS.read_text(encoding="utf-8")
    workflow = flow(MACOS)
    on = triggers(workflow)
    assert set(on) == {"push", "workflow_dispatch"}, sorted(on)
    assert on["push"] == {"branches-ignore": ["main"]}, on["push"]
    assert workflow["permissions"] == {"contents": "read"}
    assert "secrets." not in text and "pull_request_target" not in text

    pinned = {step["uses"] for job in flow(WORKFLOWS / "tests.yml")["jobs"].values() for step in job["steps"] if "uses" in step}
    job = workflow["jobs"]["macos"]
    uses = [step["uses"] for step in job["steps"] if "uses" in step]
    assert uses and set(uses) <= pinned, "every action is one tests.yml uses, at the same commit"
    assert all(len(name.split("@")[1]) == 40 for name in uses), "and each is named by a commit"
    checkout = next(step for step in job["steps"] if "actions/checkout@" in str(step.get("uses")))
    assert checkout["with"] == {"persist-credentials": False}
    assert isinstance(job.get("timeout-minutes"), int)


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
