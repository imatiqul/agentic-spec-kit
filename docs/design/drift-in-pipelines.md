# The drift check runs in the pipelines the kit ships

- **Phase and date:** Phase 13, the re-evaluation of the kit after the live test; 2026-12-07 (UTC)
- **Upstream and reference:** `docs/prompts/spec/11-traceability-and-audit.md` (TRC-8, TRC-10); `docs/limits.md`, "Found by using it on a real change, and not fixed": "The check for code that changes with no spec does not run in the pipelines the kit ships"; `docs/design/first-outside-review.md` (REV-12), which gave the GitLab file its answer to a first push
- **Requirement IDs covered:** DRF-1 to DRF-5, new with this document. They change three pipeline files that the kit ships for projects to copy, and the documents. No check and no command of the kit changes
- **Assumptions:**
  1. On 2026-12-07 at 05:23 UTC the owner asked for the kit to be re-evaluated and retested, and for what that finds to be completed. This limit has been on the kit's own list since 2026-11-23, and it is one where a part that ships does not do what its name says.
  2. `CK-DRIFT-SPEC` keeps its rule and its place: it judges a build of the default branch, after a merge. It is not made to run on a pull request.
  3. A project that copied a pipeline file before this change keeps its copy. It takes the new template by hand, as `docs/upgrade.md` says for every copied workflow.
- **Unverified:** none of the three files has run in its system with these lines. The step of the GitHub Actions file and the script blocks of the other two were run on Linux, by the tests, with the variables set by hand.

## Why

1. **The check has never run in a pipeline.** `CK-DRIFT-SPEC` fails when a file under the paths of a spec that passed G5 changes on the default branch with no spec in the same change. It needs the list of files that changed, as `--changed-files`. The workflow that `init` copies into a project has a step named "Checks and drift on the default branch", and that step gives a base ref and no list. So does the Azure Pipelines file, and so does the GitLab CI file. In every run so far the check has passed with the note "skipped: no list of changed files was given".
2. **The first push of a branch has no commit before it.** GitHub then gives forty zeros as the commit before. The step hands that to `check` as the base, and every check that reads the base cannot run: "git ls-tree ... failed: fatal: not a tree object". In a Standard project made for this document, 33 checks could not run with the zeros as base, where 30 could not with a real commit (source 2). In Standard and Regulated a check that cannot run fails the run. The GitLab file has given no base in that case since the first review from outside, in the last week of November 2026 (REV-12); the GitHub Actions file never did.
3. **The step pastes a value into its command.** `${{ github.event.before }}` stands inside the `run:` text. Every other value in the kit's workflow files reaches its command through the environment, and a comment in the same file says so.

## What changes

On a build of the default branch, each of the three files asks git which files changed since the commit it already compares with, and gives that list to the kit. The GitHub Actions file takes the commit before the push from the environment, and gives no base and no list where there is none.

## Requirements

| ID | Requirement |
|---|---|
| DRF-1 | In `extensions/agentic/ci/agentic-checks.yml`, the step for a push to the default branch gives `check` the files that the push changed: the names `git diff --name-only --no-renames <before> HEAD` prints, in a file outside the checkout, as `--changed-files`. A renamed file counts under both names, so a file moved out of a spec's paths is seen. Where git cannot compare the two commits, the step gives no list, and the check says that it was skipped, as before. |
| DRF-2 | Where GitHub names no commit before the push, with forty zeros or with nothing, the step gives `check` no base and no list. |
| DRF-3 | The commit before the push reaches the step through the environment and is not pasted into the command. |
| DRF-4 | `extensions/agentic-connect/ci/azure-pipelines.yml` and `gitlab-ci.yml` give `connect run` the same list on a build of the default branch, compared with the commit each already uses as base there. On a pull request or a merge request they give none, as before. |
| DRF-5 | `docs/limits.md` says that the three files now pass the list, what the check sees with it, and that none of them has run in its system with these lines. `docs/design/checks.md` and the release notes say the same in their own places, and `docs/upgrade.md` names the workflow among those a project compares with its template. |

## Acceptance criteria

- **AC-001** (verifies DRF-1; needs bash and git): Given the self-test's sample as a git repository, whose spec passed G5 and names `src/demo/*`, and a second commit that changes `src/demo/greet.py` and no spec, When the script of the push step of the shipped workflow runs with the first commit as the commit before, Then `check` fails `CK-DRIFT-SPEC` and names the file. Given a second commit that also changes the spec, Then `CK-DRIFT-SPEC` passes, with no note that it was skipped. Given a second commit that moves the file out of `src/demo/`, Then the check fails and names the file where it was.
- **AC-002** (verifies DRF-2): Given the same repository, When the script runs with forty zeros as the commit before, and again with none, Then no check says that a tree could not be read, and `CK-DRIFT-SPEC` passes with the note that it was skipped.
- **AC-003** (verifies DRF-3): Then no `run:` text of the workflow holds `github.event.before`, and the step's environment does.
- **AC-004** (verifies DRF-4; needs bash and git): Given a repository with two commits, When the check script of the Azure Pipelines file runs with its variables set as on a build of `main`, and the check script of the GitLab CI file as on a push to the default branch, Then each calls the kit with `--changed-files` and a file that names what the second commit changed. When they run as on a pull request and on a merge request, Then neither gives `--changed-files`.
- **AC-005** (verifies DRF-5): Then `docs/limits.md` no longer says that the check is skipped in every run, and says that none of the three files has run in its system with the list; and `docs/upgrade.md` names `agentic-checks.yml`.

## What this does not do

- **It does not run the check on a pull request.** There the gate and amendment checks judge the change. `CK-DRIFT-SPEC` stays the check of what reached the default branch.
- **It does not see more than the base shows.** The Azure file compares a build of `main` with the commit before it, so of several commits pushed at once only the last is compared, and its list is as short. That limit is the base's, and it stays.
- **It does not change a project's copy.** The reference repository's copy of `agentic-checks.yml` is its template of 2026-11-27, and GitHub Actions are off there since 2026-12-01.
- **It does not make a forced push pass.** Where the commit before is named and this clone does not have it, the base is still given, and the checks that read it still say that they could not run.

## Decisions made here that are the owner's to change

1. The list holds a renamed file under both names (`--no-renames`). Without that, a file moved out of a spec's paths would show under its new name alone and pass.
2. On a first push the GitHub Actions step gives no base, as the GitLab file does. The other way is to leave the run red, which is what happens today.

## Sources

1. The kit as `main` has it at `3ff6303`: `extensions/agentic/ci/agentic-checks.yml`, the two files under `extensions/agentic-connect/ci/`, and `ck_drift_spec` in `extensions/agentic/scripts/agentic_kit/checks_trace.py`.
2. A project made on 2026-12-07 at 06:14 UTC with Spec Kit 1.4.3 and the Standard profile, with `init` and `team init` run and everything committed: `agentic.py check --base-ref 0000000000000000000000000000000000000000` and `agentic.py check --base-ref HEAD`, at 06:36 UTC.
3. `docs/limits.md` as `main` has it at `3ff6303`, line 82.
