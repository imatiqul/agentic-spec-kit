"""Which PowerShell runs install.ps1 (WIN-13 and WIN-14, docs/design/windows-powershell.md).

Each test is named after the acceptance criterion it proves. AC-003 is met by a run of the pipeline's Windows job and
not by a test. Nothing here needs Windows, PowerShell or Spec Kit: the systems are stood in for.
Run: python -m pytest tests/test_windows_powershell.py -q
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_install_walk as walk  # noqa: E402

BASH = "C:/Program Files/Git/bin/bash.exe"
PWSH, POWERSHELL = "C:/Program Files/PowerShell/7/pwsh.EXE", "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.EXE"


def a_system(monkeypatch, name: str, programs: dict, bash=BASH) -> list:
    """The install scripts the tests would run on a system called `name` (`nt` is Windows) that has `programs`."""
    monkeypatch.setattr(walk.os, "name", name)
    monkeypatch.setattr(walk.shutil, "which", lambda program, *args, **kwargs: programs.get(program))
    monkeypatch.setattr(walk, "bash_program", lambda: bash)
    return walk.installers()


# ── WIN-13: install.ps1 once under each PowerShell the system has ───────────────────

def test_AC_001_on_windows_install_ps1_runs_once_under_each_powershell_that_is_there(monkeypatch):
    both = a_system(monkeypatch, "nt", {"pwsh": PWSH, "powershell": POWERSHELL})
    assert [name for name, _, _ in both] == ["install.ps1", "install.ps1-windows-powershell", "install.sh"]
    for (name, before, after), program in zip(both, (PWSH, POWERSHELL)):
        assert before[0] == program, f"{name} is started with {before[0]}"
        assert before[1:5] == ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File"] and before[-1] == "-Project"
        assert before[5] == str(ROOT / "scripts" / "install.ps1") and after == ["-Profile", "lite"]   # as text: with the system stood in for, a new Path is a Windows one
    assert both[2][1][0] == BASH, "install.sh is run through bash, as before"

    assert [(name, before[0]) for name, before, _ in a_system(monkeypatch, "nt", {"pwsh": PWSH})] == [("install.ps1", PWSH), ("install.sh", BASH)]
    assert [(name, before[0]) for name, before, _ in a_system(monkeypatch, "nt", {"powershell": POWERSHELL})] == \
        [("install.ps1-windows-powershell", POWERSHELL), ("install.sh", BASH)]
    assert [name for name, _, _ in a_system(monkeypatch, "nt", {})] == ["install.sh"]
    assert a_system(monkeypatch, "nt", {"pwsh": PWSH, "powershell": POWERSHELL}, bash=None)[-1][0] == "install.ps1-windows-powershell", "with no bash, the two alone"

    # Off Windows install.ps1 is not run, whatever is installed (UPR-4).
    for elsewhere in ("posix", "java"):
        assert [name for name, _, _ in a_system(monkeypatch, elsewhere, {"pwsh": "/usr/bin/pwsh", "powershell": "/usr/bin/powershell"}, bash="/usr/bin/bash")] == ["install.sh"]

    # A name is one that `-k` takes, each case has its own, and `-k install.ps1` takes both PowerShells' cases.
    names = [name for _, name in walk.POWERSHELLS]
    assert [program for program, _ in walk.POWERSHELLS] == ["pwsh", "powershell"], "PowerShell 7 first, as before"
    assert len(set(names)) == 2 and all(re.fullmatch(r"[A-Za-z0-9._-]+", name) and name.startswith("install.ps1") for name in names), names
    assert "install.sh" not in names and not any(name.startswith("install.sh") for name in names)


# ── WIN-14: the documents say which PowerShell has run the script ───────────────────

def test_AC_002_the_guide_and_the_limits_say_which_powershell_has_run_the_script():
    def text(rel: str) -> str:
        return " ".join((ROOT / rel).read_text(encoding="utf-8").split())

    guide, limits = text("docs/install.md"), text("docs/limits.md")
    for rel, document in (("docs/install.md", guide), ("docs/limits.md", limits)):
        for words in ("Windows PowerShell 5.1 (`powershell`)", "PowerShell 7", "`pwsh`", "the pipeline's page on GitHub has the runs since"):
            assert words in document, f"{rel} does not say: {words}"
    for words in ("Until 2026-12-12 the pipeline ran it under PowerShell 7 alone", "on that day, when this was written, it had not yet run under Windows PowerShell 5.1",
                  "Spec Kit 1.5.0 says that Windows PowerShell 5.1 is deprecated for its own PowerShell scripts", "those are Spec Kit's scripts, not this one",
                  "In the last line `pwsh` takes the place of `powershell`"):
        assert words in guide, f"docs/install.md does not say: {words}"
    for words in ("Until 2026-12-12 the pipeline ran `install.ps1` under PowerShell 7 alone", "the script had never run under Windows PowerShell 5.1",
                  "reading is not running", "Since that day the tests run it once under each PowerShell the system has",
                  "On that day, when this was written, the Windows job had not yet run with the change",
                  "are run by none of the kit's tests"):
        assert words in limits, f"docs/limits.md does not say: {words}"
    assert "was not looked into" not in limits.split("The newest tested release is Spec Kit")[1].split("- **")[0], "the limits still say that nobody looked"
