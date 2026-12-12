# Which Spec Kit releases the kit accepts

- **Phase and date:** Phase 13, the re-evaluation of the kit after the live test; 2026-12-07 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3` (charter D6), the release the kit was built on; `specify-cli` 1.4.8, the newest release on PyPI on 2026-12-07; `docs/prompts/spec/16-adapters.md` (ADP-1); `docs/limits.md`, "Found by a newcomer's walk on 2026-11-25, and not fixed"
- **Requirement IDs covered:** UPR-1 to UPR-5, new with this document. They change one command, `init`; one check, `CK-UPSTREAM-PIN`; the kit's own pipeline; and the documents. No other check or command changes
- **Assumptions:**
  1. On 2026-12-07 at 05:23 UTC the owner asked for the kit to be re-evaluated and retested, and for what that finds to be completed. This is the first thing it found.
  2. Charter D6 stays as it is: the kit is built on `v1.4.3`, and every manifest of the kit still asks for that release or a later one. This document does not move that pin. It says what the kit does with a later release, which no document decided until now.
  3. "Tested" means one thing here: the kit's own pipeline installs the kit into a new project through that release and walks the newcomer's path there (`tests/test_install_walk.py`). It does not mean that every command of the kit was tried on that release by a person.
  4. A release newer than the newest tested one is let through with a note, not held. Upstream published five releases in the fifteen days after `v1.4.3`. A kit that fails on each of them fails for every newcomer most of the time.
  5. A project's pin is the project's own. `init` writes it once; a person moves it later, in `kit.yml`, on a pull request.
- **Unverified:** the change to the pipeline has not run on GitHub. Spec Kit 1.4.8 was installed here with `pip` on Linux, on Python 3.12; on Windows the pipeline keeps `v1.4.3`.
- **Since then:** on 2026-12-08 the pipeline's Linux job with Spec Kit 1.4.8 ran on GitHub for the first time, on pull request 17, and passed. Upstream published 1.4.9 on 2026-12-08 and 1.5.0 on 2026-12-09. On 2026-12-12 the kit's tests passed with 1.5.0 on Linux, where this was written, and the owner moved the newest tested release to it. "Changed on 2026-12-12", below, has that and UPR-6.

## Why

Since 2026-11-25 `docs/limits.md` has said that a newer Spec Kit fails the first `doctor`: `init` writes `speckit: "1.4.3"` into `kit.yml` whatever is installed, and `CK-UPSTREAM-PIN` asks that the installed release is the pinned one. The install guide tells a newcomer to install `specify-cli==1.4.3`. Nothing decided which later releases the kit accepts.

On 2026-12-07 this was looked at again (sources 1 and 2).

1. **Upstream moves every few days.** PyPI holds `specify-cli` 1.4.3 from 2026-11-19, 1.4.5 from 2026-11-25 and 1.4.8 from 2026-12-04, with 1.4.4, 1.4.6 and 1.4.7 between them. Upstream's own install line asks for its latest release tag, and `uv tool install specify-cli` without a version installs 1.4.8 today.
2. **The kit installs and runs on 1.4.8, and then fails its own first check.** With Spec Kit 1.4.8, the tests that install the kit through Spec Kit (`tests/test_install_walk.py`, `tests/test_first_live_runs.py`, `tests/test_mcp.py`) gave 47 passed and 1 failed on the kit's files as `main` has them at `3ff6303`. The one failure is the newcomer's walk at `doctor`: "Spec Kit 1.4.8 is installed but kit.yml pins 1.4.3". Every other step of the walk passed: the install through `install.sh`, `init`, `team init`, the checks, the self-test, and the MCP extension installed with `specify extension add`.
3. **So the first thing a newcomer sees is a failure that is not about them.** Someone who follows upstream's install line and then this kit's guide gets a red `doctor` before they have written a spec.

## What changes

**`init` writes the release the project was set up with.** Spec Kit records it in `.specify/init-options.json` when `specify init` runs. That release becomes the project's pin. Where the file is missing, the pin is `1.4.3`, as before.

**`CK-UPSTREAM-PIN` still holds a project to its pin**, and now also says where that pin stands against what this version of the kit was tried on: older than the kit supports fails; newer than the newest tested release passes with a note.

**The two ends are written in one place** in the kit's code, and a test keeps the manifests, the template, the pipeline and the install guide in step with them. The pipeline installs the kit through both ends.

## Requirements

| ID | Requirement |
|---|---|
| UPR-1 | `init` writes as `upstream.speckit` in `kit.yml` the release named by `speckit_version` in `.specify/init-options.json`, without a leading `v`. Where that file is missing, cannot be read, or names nothing that reads as a release, it writes the oldest release the kit supports. A `kit.yml` that exists is left as it is, as before, unless `--force` is given. |
| UPR-2 | `CK-UPSTREAM-PIN` fails, as before, where `kit.yml` names no pin and where the release in `.specify/init-options.json` is not the pinned one. It also fails where the pin is older than the oldest release the kit supports, and names that release. Where the pin is newer than the newest release this version of the kit was tested with, it passes and leaves a note that names both releases and says what was tested: that the kit's own pipeline installs the kit through that release. A release is read by its three numbers; what follows them, as in `1.4.9.dev0`, is left out of the comparison. A pin that does not read as a release is compared with nothing, and the check says so in a note. |
| UPR-3 | The oldest release the kit supports and the newest it was tested with are written once, in `agentic_kit/upstream.py`. A test fails when any of these differs from them: the `requires.speckit_version` of every extension, preset, bundle and workflow manifest of the kit, which asks for the oldest or later; the release the kit's own pipeline installs in its Windows job, which is the oldest; the release it installs in one Linux job, which is the newest tested; and the two releases the install guide names. |
| UPR-4 | The kit's own pipeline installs Spec Kit at the newest tested release in the Linux job that runs Python 3.13, so that the tests that install the kit through Spec Kit run there and no longer skip. The Linux job on Python 3.10 keeps running without Spec Kit, where those tests skip. The Windows job keeps the oldest release. The walk runs `install.ps1` on Windows only: GitHub's Linux runners have PowerShell, and that script writes its paths with backslashes (added on 2026-12-07, before this change was first pushed). |
| UPR-5 | The install guide no longer tells a newcomer to install one release. It says which releases the kit was tested with, what `doctor` says about a later one, and how a project moves its pin. `docs/limits.md`, the README, `docs/design/checks.md` and the release notes say what changed and what is still not known: that a later release may change what the kit relies on, and that nobody has tried the kit on one before it is published. |

## Acceptance criteria

- **AC-001** (verifies UPR-1): Given a project whose `.specify/init-options.json` names `1.4.8`, When `init` runs, Then `kit.yml` pins `1.4.8` and `CK-UPSTREAM-PIN` passes with no note. Given the same file with `v1.4.5`, Then the pin is `1.4.5`. Given no such file, or one that names no release, Then the pin is the oldest supported release. Given a `kit.yml` that pins `1.4.3` already and an `init` without `--force`, Then the pin stays.
- **AC-002** (verifies UPR-2): Given the pin and the installed release both at the newest tested release, Then the check passes with no note. Given both at a later patch release, a later minor release, or a later release with `.dev0` after its numbers, Then it passes with a note that names that release and the newest tested one. Given both at a release older than the oldest supported, Then it fails and names the oldest supported. Given an installed release that is not the pin, Then it fails as before, whatever the two are. Given a pin that does not read as a release, Then the check says in a note that it compared it with nothing.
- **AC-003** (verifies UPR-3, UPR-4): Then every manifest of the kit asks for the oldest supported release or later; the template's pin is filled by `init`; the pipeline's Windows job installs the oldest release, and its Linux job on Python 3.13 installs the newest tested one; and the install guide names both.
- **AC-004** (verifies UPR-1, UPR-2, with Spec Kit installed): Given whichever release of Spec Kit is installed where the tests run, When the newcomer's walk reaches `doctor`, Then no check fails. This is `tests/test_install_walk.py` as it stands: on 1.4.8 it fails before this change and passes after it.
- **AC-005** (verifies UPR-5): Then the install guide's first command installs Spec Kit without naming one release; and `docs/limits.md` says that a release newer than the newest tested one passes with a note, and that nobody tries the kit on a release before upstream publishes it.

## What this does not do

- It does not move charter D6. The kit is still built on `v1.4.3`.
- It does not try the kit on a release when upstream publishes one. A person moves the newest tested release, with a run of the pipeline as the evidence.
- It does not hold a project on a release the kit has not seen. The note says so, and `doctor` prints notes; someone who reads only the count of passes does not see it.
- It does not follow Spec Kit when a person upgrades it in a project. The pin in `kit.yml` and the release in `.specify/init-options.json` are both that project's files, and the check compares the two as before.
- It does not look at upstream's catalogs or at what a later release adds, such as its own MCP server. Only the install and the newcomer's walk were tried on 1.4.8.

## Decisions made here that are the owner's to change

1. A release newer than the newest tested one passes with a note. The other way would be to fail on it, as the kit did until now, or to fail on a new minor release only.
2. The project's pin is the release that set the project up, not one fixed release for every project.
3. The newest tested release is `1.4.8`, the newest on PyPI on 2026-12-07.

## Changed on 2026-12-12: the newest tested release moves to 1.5.0

Upstream published 1.4.9 on 2026-12-08 and 1.5.0 on 2026-12-09 (source 3). On 2026-12-12 the kit's tests ran with 1.5.0 on Linux with Python 3.13, on the kit as pull request 17 had it: 950 passed, and the 2 that need a clone of the healthcare repository were skipped (source 4). The agent told the owner, and said that moving the newest tested release touches the charter's D6. The owner answered "move to 1.5.0" at 19:49 UTC. This is the move that "What this does not do" leaves to a person.

| ID | Requirement |
|---|---|
| UPR-6 | The newest release the kit was tested with is 1.5.0. `agentic_kit/upstream.py` says so, and what UPR-3 holds to it follows: the pipeline's Linux job on Python 3.13 installs 1.5.0, and the install guide names it. The release workflow's job that tests installs the newest tested release as well, and a test holds it to that, which no test did. The notice, the README, the install guide, the limits and the charter's D6 name 1.5.0 where they named 1.4.8 as the newest tested release. A sentence that carries a date and says what was tried on that date stays as it is. |

- **AC-006** (verifies UPR-6): Then the newest tested release in `agentic_kit/upstream.py` is 1.5.0; the release workflow's job that tests installs it, and no other release; `NOTICE.md`, the README, `docs/install.md`, `docs/limits.md` and the charter's D6 name it as the newest tested release, and none of them still names 1.4.8 as that; and `CK-UPSTREAM-PIN` passes with no note at 1.4.8, 1.4.9 and 1.5.0, and with a note that names 1.5.0 at 1.5.1 and at 1.6.0. AC-003 holds the pipeline's Linux job and the install guide to the same release, as before. Given the change pushed, When GitHub runs the pipeline, Then its Linux job on Python 3.13 passes with Spec Kit 1.5.0. That last part is the run the move asks for, and it is met by a run and not by a test.

What this does not do:

- **It does not try 1.5.0 on Windows or macOS.** The Windows job keeps the oldest release, 1.4.3.
- **It does not keep 1.4.8 in the pipeline.** The pipeline tries the two ends. A release between them is one it no longer installs.
- **It does not look into what 1.4.9 and 1.5.0 change.** Upstream's list of changes was read and no more. It says that 1.5.0 deprecates Windows PowerShell 5.1; what that means for `install.ps1`, which the install guide starts with `powershell`, was not looked into.

Unverified: the pipeline has not run with 1.5.0 on GitHub. Its first run is the owner's push of this change.

One decision here is the owner's to change: the pipeline installs the two ends and nothing between them. A third job on 1.4.8 would keep trying the release most projects were set up with until this week.

## Sources

1. `https://pypi.org/pypi/specify-cli/json`, read on 2026-12-07 between 05:25 and 05:35 UTC: the upload times of 1.4.3, 1.4.5 and 1.4.8, and 1.4.8 as the newest release.
2. The kit's files as `main` has them at `3ff6303`, with `specify-cli==1.4.8` installed by `pip` into a virtual environment on Python 3.12.3, on Linux, on 2026-12-07 between 05:25 and 05:35 UTC: `python -m pytest tests/test_install_walk.py tests/test_first_live_runs.py tests/test_mcp.py -q`.
3. `https://pypi.org/pypi/specify-cli/json`, read on 2026-12-12 at 19:29 UTC: 1.4.9 uploaded on 2026-12-08, 1.5.0 on 2026-12-09, and 1.5.0 as the newest release. Upstream's `CHANGELOG.md` on its main branch, read at the same time, for what 1.4.9 and 1.5.0 list as changed.
4. The kit's files as `6f417eb` has them, with `specify-cli==1.5.0` and `pytest==9.1.1` installed by `pip` into a virtual environment on Python 3.13.18, on Linux, on 2026-12-12 between 19:30 and 19:38 UTC: `python -m pytest tests -q -rs`.
