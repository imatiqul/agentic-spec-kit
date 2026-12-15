"""Whether the path guard is on, on this machine: what `doctor` says after its checks (REL-49).

The guard is a command that a coding agent's runtime runs before each tool call, through a hook that Spec Kit
writes into the agent's settings. Three things turn it off without a word: no hook was written, as after
`specify bundle install` alone; the Python that the hook starts is not there; or that Python has no PyYAML, so
the guard cannot load the kit. This module reads the hook and starts that Python, and says what it finds.

It reports and decides nothing: whether the guard is on is a fact of one machine, and `doctor` ends with the code
its checks give. Uses the standard library alone.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

GUARD = "speckit.agentic-team.guard"
HEADING = "The path guard on this machine:"
# (the runtime, the name Spec Kit keeps its integration under, the file Spec Kit writes the hook into)
PLACES = (("Claude Code", "claude", ".claude/settings.json"), ("GitHub Copilot", "copilot", ".github/hooks/speckit.json"))
VENVS = (".venv/Scripts/python.exe", ".venv/bin/python")
THE_LINES = '`specify extension disable agentic-team` and `specify extension enable agentic-team` (docs/install.md, "Install by name")'
NOT_A_RUN = ("This is what those Pythons do when `doctor` starts them from the project's root. No coding agent's runtime has run the guard "
             "(docs/limits.md).")


def commands(root: Path, place: str) -> list[str] | None:
    """The commands in that file that run the guard before a tool call, for this system; None where the file is not there or is not JSON."""
    try:
        data = json.loads((root / place).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    hooks = data.get("hooks") if isinstance(data, dict) else None
    keys = ("powershell", "command", "bash") if os.name == "nt" else ("bash", "command")   # GitHub Copilot's entry has one command for each system
    found = []
    for event, entries in (hooks.items() if isinstance(hooks, dict) else ()):
        if str(event).lower() != "pretooluse" or not isinstance(entries, list):
            continue
        for entry in entries:
            inner = entry.get("hooks") if isinstance(entry, dict) and isinstance(entry.get("hooks"), list) else [entry]   # Claude Code nests them
            for hook in inner:
                texts = [hook[key] for key in keys if isinstance(hook, dict) and isinstance(hook.get(key), str) and GUARD in hook[key]]
                found += texts[:1]
    return found


def python_of(command: str) -> str:
    """The program that a hook's command starts: its first word, without PowerShell's call sign and without quotes."""
    text = command.strip()
    if text.startswith("&"):
        text = text[1:].lstrip()
    if text[:1] in ("'", '"'):
        end = text.find(text[0], 1)
        return text[1:end] if end > 0 else text[1:]
    return text.split()[0] if text.split() else ""


def first_on(folders, names) -> str | None:
    """The first file that one of these folders holds under one of these names. A folder's place in the list counts before a name's, and an empty
    entry is no folder: a shell does not take it for the current one."""
    for folder in folders:
        for name in names if folder else ():
            file = os.path.join(folder, name)
            if os.path.isfile(file):
                return file
    return None


def where_a_shell_finds(program: str, windows: bool | None = None, env=None) -> str | None:
    """The file that a shell starts for a program's bare name: the first of that name in the folders of PATH (REL-56).

    On Windows that is not the file a program gets when it starts another by its bare name: Windows looks first in the folder that the starting
    program was loaded from, so `python` started from a Python is the `python.exe` next to it, whatever the path says. A shell goes along the path,
    and tries the name with each ending of PATHEXT."""
    env = os.environ if env is None else env
    if not (os.name == "nt" if windows is None else windows):
        return shutil.which(program, path=env.get("PATH"))
    endings = [ending for ending in env.get("PATHEXT", os.pathsep.join((".COM", ".EXE", ".BAT", ".CMD"))).split(os.pathsep) if ending]
    as_it_is = any(program.lower().endswith(ending.lower()) for ending in endings)
    folders = [folder.strip('"') for folder in env.get("PATH", "").split(os.pathsep)]
    return first_on(folders, [program] if as_it_is else [program + ending for ending in endings])


def has_pyyaml(python: str, root: Path) -> bool | None:
    """True where that Python starts from the project's root and has PyYAML, False where it starts and has none, None where it does not start."""
    if "/" in python or "\\" in python:      # a path: Spec Kit names the project's own .venv from the project's root
        named = Path(python) if Path(python).is_absolute() else root / python
        if not named.is_file():
            return None
        program = str(named)
    else:
        program = where_a_shell_finds(python)     # the file a shell would start, and not the bare name (REL-56)
        if program is None:
            return None
    try:
        done = subprocess.run([program, "-c", "import yaml"], cwd=str(root), capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.returncode == 0


def section(root: Path) -> list[tuple[str, list[str]]]:
    """One line for each runtime the project is set up for: whether the guard is on there, and why."""
    lines = []
    for runtime, integration, place in PLACES:
        found = commands(root, place)
        if found is None and not (root / ".specify" / "integrations" / f"{integration}.manifest.json").is_file():
            continue   # the project is not set up for this runtime
        if not found:
            lines.append(f"{runtime}: not wired. No hook in {place} names the guard, so nothing runs it. {THE_LINES} write the hook.")
            continue
        python = python_of(found[0])
        starts = has_pyyaml(python, root)
        if starts:
            lines.append(f"{runtime}: on. The hook in {place} starts `{python}`, and that Python has PyYAML here.")
        elif starts is None:
            lines.append(f"{runtime}: OFF. The hook in {place} starts `{python}`, and no such program starts from the project's root. Claude Code then "
                         "stops no call; GitHub Copilot, by GitHub's reference, refuses every one.")
        else:
            its_own = next((rel for rel in VENVS if (root / rel).is_file() and rel != python.replace("\\", "/")), None)
            if its_own and has_pyyaml(its_own, root):
                lines.append(f"{runtime}: on, by a hand-over. The hook in {place} starts `{python}`, which has no PyYAML here; the guard hands over "
                             f"to the project's `{its_own}`, which has.")
            else:
                lines.append(f"{runtime}: OFF. The hook in {place} starts `{python}`, which has no PyYAML here, and the project has no `.venv` that "
                             "has. The guard lets every call through and says nothing. Install PyYAML for that Python, or make a `.venv` with PyYAML "
                             "in the project's root.")
    if not lines:
        lines.append("no settings of Claude Code or of GitHub Copilot were found in this project, so no runtime runs the guard here.")
    return [(HEADING, lines + [NOT_A_RUN])]
