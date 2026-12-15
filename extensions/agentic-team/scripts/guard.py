#!/usr/bin/env python3
"""Pre-tool-use event script for the agentic-team extension. Reads one tool call as JSON on stdin.

Exit 0 allows the call. Exit 2 blocks it; the reason is written to stderr.

Where the Python that starts this script cannot load the kit, for want of PyYAML, the script starts itself once
more with the project's own `.venv`, if the project has one, and ends as that Python ends (REL-48). With no such
Python it allows the call, as it always did: `doctor` says whether the guard is on.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                      # <extensions>/agentic-team/scripts
CORE = HERE.parent.parent / "agentic" / "scripts"           # <extensions>/agentic/scripts
HANDED_OVER = "AGENTIC_GUARD_HANDED_OVER"                   # set for the Python this script hands over to: it hands over to no other
sys.dont_write_bytecode = True
sys.path.insert(0, str(CORE))


def the_projects_python():
    """The Python of the project's own `.venv`, where there is one and this script does not already run in it; else None."""
    project = HERE.parents[3] if HERE.parents[2].name == ".specify" else Path.cwd()   # <project>/.specify/extensions/agentic-team/scripts
    environment = project / ".venv"
    try:   # a virtual environment's Python is often a link to the one it was made from, so the environment is compared and not the program
        if Path(sys.prefix).resolve() == environment.resolve():
            return None
    except OSError:
        return None
    for rel in ("Scripts/python.exe", "bin/python"):
        if (environment / rel).is_file():
            return environment / rel
    return None


try:
    from agentic_kit import core
    core.load_plugins(CORE)
    from agentic_kit.__main__ import main
except Exception as exc:  # noqa: BLE001 - the kit is not installed correctly; say so without blocking unrelated work
    python = None if os.environ.get(HANDED_OVER) else the_projects_python()
    if python is not None:
        try:   # the call on standard input goes to that Python, and what it says and how it ends are the guard's
            sys.exit(subprocess.run([str(python), str(Path(__file__).resolve())], env={**os.environ, HANDED_OVER: "1"}).returncode)
        except OSError:
            pass
    print(f"agentic path guard is not active: {exc}", file=sys.stderr)
    sys.exit(0)

sys.exit(main(["--root", os.getcwd(), "guard"]))
