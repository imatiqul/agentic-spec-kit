# What the first macOS run showed, and one fix

- **Phase and date:** Phase 13, after the re-evaluation; 2026-12-08 (UTC)
- **Upstream and reference:** `docs/design/macos-job.md` (MAC-1 to MAC-4), whose job this is the first run of; `docs/design/windows-first-run.md`, which did the same for Windows; `docs/design/search.md` (SRC-12), whose test is the one that failed
- **Requirement IDs covered:** MAC-5 and MAC-6. They continue the numbering of `docs/design/macos-job.md`. They change one test and one line of that document, and no code of the kit
- **Assumptions:**
  1. The owner pushed the branch `ci/macos-job` on 2026-12-08, and the push started the run. AC-004 of `docs/design/macos-job.md` asks for its result to be recorded, whatever it is. This document is that record.
  2. What failed is what one test expected, and not the kit: on macOS the kit did what it does on Linux, and passed on what git said.
- **Unverified:** the fix has not run on macOS. The next run of the job shows whether the unit tests pass there. Nothing here says that the kit works on macOS: this is one run on one runner image, with Spec Kit 1.4.3, and no person has run the kit on a Mac of their own.
- **Since then:** the second run, 48066564292, on the push of `c773b1a` on 2026-12-08 between 13:06 and 13:19 UTC, on the same runner image. The unit tests passed: 918 passed and 2 were skipped, in 10 minutes 57 seconds. The self-test passed on 109 fixtures, and the golden tasks and the demo passed. AC-006 is met. With the change of 2026-12-12 the job is one of `tests.yml` (`docs/design/macos-job.md`, "Changed on 2026-12-12").

## What the run showed

Run 48001782028, of the push of `068d423`, on 2026-12-08 between 06:23 and 06:36 UTC. The runner was GitHub's `macos-26` image for arm64, version 20261130.0538.1: macOS 26.7.2, Python 3.12.10, git 2.56.1, bash 3.2.57, Spec Kit 1.4.3 and pytest 9.2.0. PowerShell 7.6.10 was there as well.

| Step | Result |
|---|---|
| Unit tests, with the newcomer's walk through `install.sh` | 917 passed, 1 failed, 2 skipped, in 10 minutes 11 seconds |
| Self-test | passed: 109 fixtures, each as expected |
| Golden tasks | passed |
| Demo | passed |

- **The walk passed.** `install.sh` ran under the system's bash, version 3.2, and the newcomer's first steps passed after it. The walk did not take `install.ps1`, though PowerShell was there (MAC-3).
- **The two skips** are the tests that need a clone of the healthcare repository, as on every system.
- **The one failure** is `test_AC_002_a_regular_expression_and_a_search_that_ignores_case` in `tests/test_search.py`, at its last line. Given `(System;$`, a pattern git cannot compile, `search --regex` ended with 2 and said: `git did not take the pattern: fatal: -e option, '(System;$': parentheses not balanced`. The test expected that line to end in `Unmatched ( or \(`. Both endings are words of the system's own library for regular expressions. Git passes them on, and the kit passes on what git says. The second is what Linux gives, and Git for Windows too; the first is macOS's. The kit did what SRC-12 asks: it ended with 2 and said why, in one line, and it named the pattern as it was given and not as it was sent to git.

No other test of the kit holds those words. The one other test of a refused pattern, `test_AC_012_the_command_ends_with_0_with_hits_1_with_none_and_2_when_it_cannot_search`, holds the kit's own words in three places and no more, and it passed.

## What changes

| ID | Requirement |
|---|---|
| MAC-5 | The test of a pattern that git refuses holds what the kit is answerable for: that the command ends with 2 and prints one line, that the line begins with the kit's words and git's and names the pattern as it was given, and that a reason follows. It does not hold the words of the reason, which are the system's. |
| MAC-6 | The first run is recorded in this document with its counts, and `docs/design/macos-job.md` gets a dated line that points here. No other document changes: until the job has passed, no document says that the kit works on macOS (MAC-4). |

## How we will know

- **AC-005** (verifies MAC-5): Given a pattern that git cannot compile, When `search --regex` runs, Then it ends with 2 and prints one line that begins with `git did not take the pattern: fatal: -e option, '(System;$': ` and goes on. The test passes with either of the two reasons after it. Given the kit changed so that the line names the pattern as it was sent to git, Then the test fails.
- **AC-006** (verifies MAC-5 and MAC-1): Given the branch pushed again, When GitHub runs the job, Then the unit tests pass on macOS. This criterion is met by a run and not by a test.

## What this does not do

- **It does not change the kit.** The same command gives the same answer; one test asks for less.
- **It does not make macOS a job of `tests.yml`.** That is MAC-4, and it follows a run that passes.
- **It does not say that the kit works on macOS.** Of the 918 tests that ran, one failed, and this was one run.
- **It does not try the kit on a newer Spec Kit there.** The job installs what the Windows job installs, which is 1.4.3 on this branch.

## Sources

1. The log of job 147258383614 of run 48001782028, read through GitHub's API on 2026-12-08 at 06:44 UTC.
2. `tests/test_search.py` and `extensions/agentic/scripts/agentic_kit/search.py` as `068d423` has them.
