# macOS: a job that finds out

- **Phase and date:** Phase 13, the re-evaluation of the kit after the live test; 2026-12-07 (UTC)
- **Upstream and reference:** `docs/design/windows-job.md` (WIN-4 to WIN-6), which did the same for Windows on 2026-11-26; `.github/workflows/tests.yml` as `main` has it at `3ff6303`; GitHub's list of hosted runners, read on 2026-12-07
- **Requirement IDs covered:** MAC-1 to MAC-4, new with this document. They add one workflow file and one test file, and change one helper of the test that walks the install. No check and no command of the kit changes
- **Assumptions:**
  1. On 2026-12-07 at 05:23 UTC the owner asked for the kit to be re-evaluated and retested, and for what that finds to be completed. That the kit has never run on macOS is one of the things it found.
  2. A macOS runner hosted by GitHub stands for "macOS" until a person has run the same on a machine of their own, as it was taken for Windows.
  3. This branch is made from `main` and stands by itself. It can be pushed before or after the branch `fix/re-evaluation-2026-12-07`.
- **Unverified:** everything here about macOS. No part of this has run there; the job is how that gets found out. Where this was written there is no macOS, and the tests of this change read the workflow file and run nothing of it.
- **Since then:** the first run, 48001782028, on the push of `068d423` on 2026-12-08. The self-test, the golden tasks and the demo passed there, and of the unit tests 917 passed and one failed. `docs/design/macos-first-run.md` has the run and the fix (MAC-5, MAC-6). AC-004 is met: there was one run on macOS, and it is recorded. The second run, 48066564292 on the push of `c773b1a` the same day, passed. With the change of 2026-12-12 MAC-4 is carried out, as "Changed on 2026-12-12" below sets out (MAC-7, MAC-8): the job is one of `tests.yml`, and the workflow of its own is gone, with MAC-2 and with the tests of AC-001 and AC-002. The job's first run there, 49046541208 on pull request 19 on 2026-12-13: of the unit tests 957 passed, one failed and 2 were skipped. "Recorded on 2026-12-13" below has the run and the fix (MAC-9, MAC-10). AC-010 is met: the job ran the tests as `main` has them, and the result is recorded. With the fix the job passed: in run 49052000466, on pull request 19 at `372ef14` on 2026-12-13, 960 unit tests passed and 2 were skipped on macOS, and the same in run 49059665323, of `main` at `5229fa6`, after the merge. AC-013 is met.

## Why

1. **No run of the kit on macOS is on record.** The kit was written and tested on Linux. Since 2026-11-26 its tests also run on a Windows runner, and that job failed on its first run, for three reasons that reading had not shown (`docs/design/windows-first-run.md`). The kit's documents do not name macOS at all, so they do not say that it has not been tried either.
2. **macOS differs from Linux in ways the kit touches.** Its `/bin/bash` is version 3.2, and the install script is bash. Its file system does not tell upper case from lower by default. Its temporary folder is reached through a link. The kit calls `git`, `bash` and `gh` as programs and compares paths in many tests. Which of these matter is not known.
3. **The walk would take the wrong script there.** The test that walks the install takes every install script whose shell it finds. GitHub's macOS runners have PowerShell. `install.ps1` writes its paths with backslashes, for Windows, and PowerShell elsewhere hands a path to a program as it is written. The branch `fix/re-evaluation-2026-12-07` found the same for the Linux job and makes the same change to the helper.

## What it does

| ID | Requirement |
|---|---|
| MAC-1 | A workflow, `.github/workflows/tests-macos.yml`, runs on a macOS runner hosted by GitHub, named by its version, `macos-26`: the unit tests with the walk among them, the self-test, the golden tasks and the demo. It installs what the Windows job of `tests.yml` installs, by the same line. Every step runs even when an earlier one failed, and one failed step fails the job. |
| MAC-2 | The workflow does not run on the default branch until it has passed once. It runs on every other branch that is pushed, and by hand. It has no secret and no write permission, and its actions are pinned to the commits `tests.yml` pins. |
| MAC-3 | The walk takes `install.ps1` on Windows only, whatever shells the system has. The lines are the same as on the branch `fix/re-evaluation-2026-12-07`, so that the two branches merge in either order. |
| MAC-4 | When the job has passed, macOS joins `tests.yml` as a job of its own, this workflow goes, and the documents say what ran. Until then no document says that the kit works on macOS, and this change touches no other document. |

## How we will know

- **AC-001** (verifies MAC-1): Then the workflow has one job, on `macos-26`, with Python 3.12; its install step runs the same command as the install step of the Windows job in `tests.yml`; and its steps run the same four commands as that job's steps do, each also when an earlier step failed.
- **AC-002** (verifies MAC-2): Then the workflow runs on a push to any branch but `main` and when started by hand, and on nothing else; it may read the repository's contents and nothing more; its text names no secret; every action it uses is one `tests.yml` uses, at the same commit; the checkout keeps no credential; and the job has a time limit.
- **AC-003** (verifies MAC-3): Given a system that is not Windows and has PowerShell and bash, Then the walk's install scripts are `install.sh` alone. Given Windows with both, Then they are `install.ps1` and `install.sh`, in that order.
- **AC-004** (verifies MAC-1, MAC-4): Given a pushed branch that holds the workflow, When GitHub runs it, Then there is one run on macOS, and its result is recorded, whatever it is. This criterion is met by a run and not by a test.

## What this does not do

- **It does not say that the kit works on macOS.** It asks. The first run of the Windows job failed.
- **It does not make `install.ps1` run under PowerShell on macOS or Linux.** On those systems the bash script is the one to use.
- **It does not run on every pull request.** That comes with MAC-4, once the job has passed.
- **It does not try an Intel Mac.** `macos-26` is an arm64 runner.

## Decisions made here that are the owner's to change

1. The runner is `macos-26`, the newest macOS image that GitHub lists as generally available, and the one `macos-latest` points to since the middle of 2026. The kit names its Linux and Windows runners by version too.
2. Spec Kit is the release the Windows job installs, by the same line of `tests.yml`, so that the two stay in step. On `main` today that is 1.4.3.

## Sources

1. `.github/workflows/tests.yml` and `tests/test_install_walk.py` as `main` has them at `3ff6303`.
2. GitHub's documentation of its hosted runners, `https://docs.github.com/en/actions/reference/runners/github-hosted-runners`, and its changelog entry of 2026-02-26, "macos-26 is now generally available for GitHub-hosted runners", both read on 2026-12-07: the labels `macos-15` and `macos-26` for arm64, and `macos-latest`; and its changelog entry of 2026-05-14, "GitHub Actions: Upcoming image migrations", for the move of `macos-latest` to the macOS 26 image from 2026-06-15.
3. `https://github.com/actions/runner-images/issues/14150`, read on 2026-12-07: PowerShell is on every hosted runner image, the Ubuntu and macOS ones among them.
4. `docs/design/windows-job.md` and `docs/design/windows-first-run.md`.

## Changed on 2026-12-12: the job passed, and macOS joins `tests.yml`

The job's second run passed on 2026-12-08 (`docs/design/macos-first-run.md`, "Since then"), so MAC-4 is due. This section says how it is carried out. It was written on the day `main` got the release that installs by name (pull request 17). The branch was first brought up to it, and to the commits of pull request 18, which run `install.ps1` under each PowerShell (WIN-13).

- **Unverified:** the job has run twice, as a workflow of its own, on the tests as `main` had them at `3ff6303`. Of the 960 tests the kit has with this change, 42 are new since those runs and have never run on macOS: 18 of them are the tests of the release that installs by name. The first run of the job in `tests.yml` is the first to run them there, and it may fail, as the first run of the same tests on Windows did on 2026-12-08. Where this was written there is no macOS.

| ID | Requirement |
|---|---|
| MAC-7 | `tests.yml` has a job `macos` beside the Linux jobs and the Windows job: on `macos-26`, with Python 3.12. It installs what the Windows job installs, by the same line, and runs that job's four commands in its order, each also when an earlier step failed. It has a time limit, it uses the actions the other jobs use, at the same commits, and its checkout keeps no credential. It runs whenever the pipeline runs: on every pull request and on every push to `main`. `.github/workflows/tests-macos.yml` is gone. With it goes MAC-2, which kept the job off the default branch until it had passed once. |
| MAC-8 | The documents say what ran on macOS, when, and on what: `docs/limits.md` in a section of its own, `docs/install.md` beside what it says of Linux and Windows, and the README where it describes the pipeline. They say what has not run there as well. They are worded so that they stay true after the job's first run in `tests.yml`, whatever it shows. No document says that the kit works on macOS. |

- **AC-007** (verifies MAC-7; takes the place of AC-001): Then `tests.yml` has the jobs `tests`, `windows` and `macos`. The job `macos` runs on `macos-26` with Python 3.12, as a job of its own and not as a row of a matrix. Its install step runs the command of the Windows job's install step, and its steps run that job's four commands in its order, each also when an earlier step failed. It has a time limit. Every action it uses is one the other two jobs use, at the same commit, and its checkout keeps no credential.
- **AC-008** (verifies MAC-4 and MAC-7; takes the place of AC-002): Then there is no `.github/workflows/tests-macos.yml`, no workflow of the repository runs on every branch but `main`, and macOS runs in one job of `tests.yml` and nowhere else. The pipeline runs on pull requests and on pushes to `main`, as before; it may read the repository's contents and nothing more; and its text names no secret.
- **AC-009** (verifies MAC-8): Then `docs/limits.md` has a section on macOS that names both runs of 2026-12-08 with their counts, the runner, its bash and the release of Spec Kit, and says what has not run there. `docs/install.md` says since when the install is walked on macOS in the pipeline, and that no person is on record as having followed it on a Mac of their own. The README names the macOS job. Where a document said that nothing of the release ran on macOS, the sentence now carries its day.
- **AC-010** (verifies MAC-7): Given the change pushed and a pull request opened, When GitHub runs the pipeline, Then the job `macos` runs the tests as `main` has them, and its result is recorded, whatever it is. This criterion is met by a run and not by a test.

AC-003 stays. Since WIN-13 its Windows half expects `install.ps1` once under each PowerShell, and then `install.sh`.

### What this does not do

- **It does not say that the kit works on macOS.** There are two runs on one runner image, with one release of Spec Kit, and no person has run the kit on a Mac of their own.
- **It does not try a newer Spec Kit there.** The job installs what the Windows job installs, which is 1.4.3. The newest tested release, 1.5.0, runs on Linux alone.
- **It does not try an Intel Mac.** `macos-26` is an arm64 runner.

### Decisions made here that are the owner's to change

1. The job runs on every pull request and on every push to `main`, as the Windows job does. As a workflow of its own it took 13 minutes, twice.
2. Its time limit stays at 45 minutes.

### Sources

5. The log of job 147478002287 of run 48066564292, read through GitHub's API on 2026-12-08 and again on 2026-12-12.
6. `.github/workflows/tests.yml` as `main` has it at `5ec4efe`. Pull request 18 does not change it.

## Recorded on 2026-12-13: the first run in `tests.yml`, and one fix

The owner pushed the branch on 2026-12-13 and opened pull request 19. AC-010 asks for the result of the job's first run in `tests.yml` to be recorded, whatever it is.

- **Unverified:** the fix has not run on macOS. On Linux the failure appears when the shell is given an English locale, and is gone with the fix. The next run of the job shows whether the unit tests pass on macOS.

### What the run showed

Run 49046541208, of pull request 19 at `84f4f83`, on 2026-12-13 between 00:36 and 00:49 UTC. The runner was GitHub's `macos-26` image for arm64, version 20261207.0551.1: macOS 26.7.3, Python 3.12.10, git 2.56.1, bash 3.2.57, Spec Kit 1.4.3 and pytest 9.2.0.

| Step | Result |
|---|---|
| Unit tests, with the newcomer's walk through `install.sh` | 957 passed, 1 failed, 2 skipped, in 11 minutes 27 seconds |
| Self-test | passed: 109 fixtures, each as expected |
| Golden tasks | passed |
| Demo | passed |

- **Of the 42 tests that had never run on macOS, 41 passed.** The tests that install by name are among them: the Lite bundle, file for file what the install script installs, with the newcomer's walk in that project; the Standard and Regulated bundles and the MCP extension; the update to a newer release; and a changed file of each kind refused. `openssl` made the stand-in's certificate there, and none of those tests was skipped.
- **The two skips** are the tests that need a clone of the healthcare repository, as on every system.
- **The one failure** is `test_AC_007_run_here_the_steps_stop_where_they_should_and_else_call_for_one_draft_with_every_file` in `tests/test_release_by_name.py`, at its last line. The rehearsal runs the release workflow's last step, which hands `dist/*` to `gh`. The stand-in for `gh` was called once, with all 25 files of the release, each once. The test compared that list with the files as Python sorts them, `SHA256SUMS` first. The shell on the macOS runner listed `SHA256SUMS` after `presets.json`. A shell lists the files that a pattern matches in the order of the system's locale, and where the locale takes no notice of case, a name in capitals stands among the others. On Linux, with the shell given an English locale, the same test fails at the same line with the same first difference; with the fix it passes there.

The release workflow runs on GitHub's Linux runner, and `gh` takes the files in any order. Nothing of the kit or of the workflow is wrong here: the test held more than the workflow is answerable for.

### What changes

| ID | Requirement |
|---|---|
| MAC-9 | The rehearsal of the release workflow's steps holds what the workflow is answerable for at its last step: one call of `gh`, with every file of the release, each once, and nothing else. It does not hold the order of the files, which is the shell's and follows the system's locale. |
| MAC-10 | The run is recorded here with its counts. `docs/limits.md` and `docs/install.md` say what it showed: that the tests that install by name ran on macOS for the first time on 2026-12-13 and passed, with which release of Spec Kit, and what the one failure was. |

- **AC-011** (verifies MAC-9): Given the files `gh` was called with, Then the comparison finds nothing when they are the files of the release as Python sorts them, in the order the macOS runner gave, or reversed. It names what is wrong when one is missing, when one is there twice, when there is one more, and when the files are named without their folder. The rehearsal uses that comparison, and no longer the list as Python sorts it.
- **AC-012** (verifies MAC-10): Then `docs/limits.md`, in its section on macOS, names the run and its counts, says which tests that install by name passed there, and what the one failure was. Where it says of the release that installs by name that nothing ran on macOS before the change of 2026-12-12, it says that the tests first ran there on 2026-12-13 and passed. `docs/install.md` says the same of installing by name.
- **AC-013** (verifies MAC-9 and MAC-7): Given the branch pushed again, When GitHub runs the pipeline, Then the unit tests pass on macOS, or the log says what else fails. This criterion is met by a run and not by a test.

### What this does not do

- **It does not change the release workflow.** `gh` is handed `dist/*` as before.
- **It does not say that the kit works on macOS.** This is one run, on one runner image, with one release of Spec Kit; one test failed in it, and the fix has not run there.

### Sources

7. The log of job 150865203811 of run 49046541208, read through GitHub's API on 2026-12-13 at 00:50 UTC.
8. `tests/test_release_by_name.py` and `.github/workflows/release.yml` as `84f4f83` has them.
9. A locale `en_US.UTF-8`, made on Linux with `localedef` for the trial on 2026-12-13: with it bash lists `SHA256SUMS` after `presets.json`, as the macOS runner did.
