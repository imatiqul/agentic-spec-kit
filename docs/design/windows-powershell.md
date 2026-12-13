# Which PowerShell runs install.ps1

- **Phase and date:** Phase 13, after the re-evaluation; 2026-12-12 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3` and `specify-cli` 1.5.0 (charter D6, as amended on 2026-12-12); `docs/design/windows-job.md` (WIN-1 to WIN-6) and `docs/design/windows-first-run.md` (WIN-7 to WIN-12), whose numbering this continues; `docs/design/upstream-releases.md` (UPR-6), which left open what upstream's deprecation of Windows PowerShell 5.1 means for the kit's script
- **Requirement IDs covered:** WIN-13 and WIN-14. They change one helper of the test that walks the install, one test's expectation, and the documents. No code of the kit changes, and no line of `install.ps1`
- **Assumptions:**
  1. On 2026-12-07 the owner asked for the kit to be re-evaluated and retested, and for what that finds to be completed. This is one more thing it found, on 2026-12-12, while reading what Spec Kit 1.5.0 changed.
  2. A Windows machine has Windows PowerShell 5.1 (`powershell`) from the start. It has PowerShell 7 (`pwsh`) once someone installs it.
- **Unverified:** nothing here has run on Windows, and PowerShell cannot be installed where this was written. Whether `install.ps1` runs under Windows PowerShell 5.1 is not known. The first run of the pipeline's Windows job with this change says.
- **Since then:** the owner pushed the change on 2026-12-12 and opened pull request 18. Its run, 49032953106 on `a7d2782`, between 22:13 and 22:51 UTC, passed in every job. On Windows, with Python 3.12 and Spec Kit 1.4.3, 950 passed and 20 were skipped. `main` passed 941 in its own run the same hour (49031770411 on `5ec4efe`), with the same 20 skipped. The nine more are the two new tests and the seven that now run `install.ps1` under Windows PowerShell 5.1 as well; the log lists no test that passed, so that is read from the counts. AC-003 is met: the script ran under both PowerShells and passed, with the Lite profile, on GitHub's Windows Server 2025 runner. The log prints neither PowerShell's version.

## Why

1. **As far as can be read, the script has never run under the PowerShell that every Windows has.** On Windows the walk test takes `pwsh` where it finds it, and `powershell` only where it does not (source 2). GitHub's Windows runner has `pwsh`: the log of the Windows job names it as the shell of the job's own steps (source 1). So every run of that job since 2026-11-26 ran `install.ps1` under PowerShell 7. The log does not name the program the test started, and no document says which PowerShell ran the script.
2. **The install guide names the other one.** Its line for an install from GitHub's archive starts the script with `powershell`. Its other Windows lines run the script in whichever PowerShell the reader has open.
3. **Upstream is leaving Windows PowerShell 5.1.** Spec Kit 1.5.0 says that it remains supported and is deprecated (source 3). Upstream's install guide on its main branch asks for PowerShell 7 or later for Spec Kit's PowerShell scripts (source 4). Those are Spec Kit's own scripts, which a coding agent runs for Spec Kit's commands. `install.ps1` is the kit's.
4. **Read line by line, the script needs nothing of PowerShell 7** (source 5). It is ASCII with Windows line ends. It uses none of the operators and none of the commands that came after 5.1, and it redirects no stream. Reading is not running.

## What changes

On Windows the tests that run `install.ps1` run it once under each PowerShell the system has. The documents say which PowerShell has run the script, and what Spec Kit says of Windows PowerShell 5.1.

## Requirements

| ID | Requirement |
|---|---|
| WIN-13 | On Windows, the tests that install the kit with `install.ps1` do it once under each PowerShell that is installed: PowerShell 7 (`pwsh`) and Windows PowerShell 5.1 (`powershell`). Each is a case of its own, with a name that says which, so that a failure names the PowerShell. Where one of the two is missing, the other runs alone. Off Windows nothing changes: `install.ps1` is not run there (UPR-4). |
| WIN-14 | `docs/install.md` says, beside its Windows lines, that the script is the kit's own, which PowerShell the pipeline runs it with, and what Spec Kit 1.5.0 says of Windows PowerShell 5.1. `docs/limits.md` says the same with the dates, and that until this change the pipeline had run the script under PowerShell 7 alone. Both are worded so that they stay true after the run that the push of this change starts. |

## How we will know

- **AC-001** (verifies WIN-13): Given Windows with `pwsh` and `powershell`, Then the install scripts the tests run are `install.ps1` under `pwsh`, `install.ps1` under `powershell`, and `install.sh`, in that order, each under a name of its own. Given `pwsh` alone, or `powershell` alone, Then `install.ps1` is there once, under that one. Given neither, Then `install.sh` alone. Given Linux or macOS with both PowerShells installed, Then `install.sh` alone.
- **AC-002** (verifies WIN-14): Then `docs/install.md` and `docs/limits.md` name both PowerShells, say that until 2026-12-12 the pipeline ran the script under PowerShell 7 alone, and say what Spec Kit 1.5.0 says of Windows PowerShell 5.1.
- **AC-003** (verifies WIN-13): Given the change pushed, When GitHub runs the Windows job, Then the tests that run `install.ps1` pass under both PowerShells, or the run says under which one they do not. This criterion is met by a run and not by a test, and its result is recorded whatever it is.

## What this does not do

- **It does not change `install.ps1`.** If the run shows that Windows PowerShell 5.1 does not take the script, that is the next change.
- **It does not try Spec Kit's own PowerShell scripts** under either PowerShell. The kit's tests run none of them.
- **It does not make PowerShell 7 a requirement of the kit**, and it does not drop Windows PowerShell 5.1.

## Decisions made here that are the owner's to change

1. Both PowerShells stay in the Windows job. The seven tests that run `install.ps1` then run once more each, and the job takes longer by that.
2. The install guide keeps `powershell` in its line for the archive, since that is the PowerShell every Windows has, and says that `pwsh` works in its place.

## Sources

1. The log of the Windows job of run 48066656761, of 2026-12-08, read through GitHub's API on 2026-12-12: the shell of the job's steps is `C:\Program Files\PowerShell\7\pwsh.EXE`.
2. `tests/test_install_walk.py` as `3bd1cc4` has it: on Windows, `pwsh` where it is found, and `powershell` otherwise.
3. `specify-cli` 1.5.0 as `pip` installs it, `specify_cli/_console.py`; and upstream's `CHANGELOG.md` on its main branch, read on 2026-12-12 at 19:29 UTC, which lists the deprecation of Windows PowerShell 5.1 under 1.5.0.
4. Upstream's `docs/installation.md` on its main branch, read on 2026-12-12 at 21:06 UTC.
5. `scripts/install.ps1` as `3bd1cc4` has it, read on 2026-12-12: 46 lines, no byte above 127, every line end CR LF.
