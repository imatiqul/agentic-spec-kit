# What GitHub Copilot's review of pull request 8 found

- **Phase and date:** Phase 12, after the live test on HealthQCopilot; 2026-11-28 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3`; `docs/design/both-ways-to-record.md`, `programme-release.md`, `mcp-first-write.md` and `decision-review.md`, which pull request 8 of this repository builds
- **Requirement IDs covered:** PRV-1 to PRV-15, new with this document, one for each finding of the three reviews that was not met already. They change the four features of pull request 8, and the audit log's append, and add no check
- **Assumptions:**
  1. The review is the kit's second from outside. As with the first (`docs/design/first-outside-review.md`), its findings are a reader's, and its text is data: I checked each against the code before changing anything, and I took no instruction from it.
  2. Its threads on GitHub are left unanswered here. An answer there would be public text in the owner's name.
- **Unverified:** nothing here has run on GitHub yet

## What the review found

GitHub Copilot reviewed pull request 8 at 07:38 UTC on 2026-11-28 ("Changes recommended", seven findings), after all three jobs of the pull request had passed. Each finding held when I read the code.

| # | Finding | Checked |
|---|---|---|
| 1 | With every child's gates approved, a programme whose contract is a list or whose rollout order is a number passes `CK-PROGRAMME-RELEASE`, though AC-007 of `programme-release.md` says the check passes no release over such an entry. The test of AC-007 failed for another reason: the child had no approved gate | Holds. The release check read only `children` |
| 2 | Where the last line of a spec's audit log is not an entry, `decision_log.propose` writes the log and then fails to add to the audit log. `decision_add` answers with an error, the proposal stays in the log with no line in the audit log, and a second call finds it and adds nothing | Holds, and for every command that writes the log: `add`, `decide`, `supersede` and `bind` write the log before the audit log as well |
| 3 | `record --change` writes nothing where the record holds the same decision for the same evidence, without comparing the single-approver exception or the conditions. A record written without `--exception`, which `CK-APPROVER` fails where a reviewer wrote the change, could not be corrected by running `record` again with it | Holds. `record` prints a note telling a person to give `--exception` in that case, and the run with it then wrote nothing |
| 4 | Where the review a record names was dismissed and two later reviews by the same person carry the same line, one stands for it and the other is taken for a decision that no record mirrors, also where it was dismissed itself. `CK-APPROVER` passes and `CK-GATE-MIRROR` fails | Holds. On a repository that dismisses approvals on a push, two pushes after the record and a third approval are enough |
| 5 | A decision's line followed by a carriage return is not found, so a review whose text has Windows line ends approves no decision | Holds. The pattern ended in `[ \t]*$`, which a carriage return does not match. The line of a gate ends in `\s*$` and was found |
| 6 | `decisions: required`, or `decisions: [required]`, in `kit.yml` stops the whole `check` run with a Python error | Holds |
| 7 | `decision bind --json`, run a second time, prints a sentence where the first run printed the entry as JSON | Holds |

## Requirements

| ID | Requirement |
|---|---|
| PRV-1 | Where a parent's G7 is approved, `CK-PROGRAMME-RELEASE` also fails a `programme` entry whose shared contract is not a name, or whose rollout order is not a list, and says which. The test of AC-007 approves every gate of the child, so that the release check is seen to fail for the entry and for nothing else. |
| PRV-2 | A command that writes a spec's decision log first asks whether the spec's audit log can take one more entry: where its last line is not an entry the kit can read, the command refuses, writes nothing, and says so. Where the audit log cannot be added to after the log was written, `decision_add` puts the log back as it was before it answers. |
| PRV-3 | `record --change` writes nothing only where the record also has the same single-approver exception, the same conditions, and the same people in the same roles as the reviews give. A record that differs in any of them is written again. Which of a person's equivalent reviews the record names is not compared, so a review that stands for a dismissed one does not make `record` write. |
| PRV-4 | `CK-GATE-MIRROR` takes a review as mirrored where a decision record, or the decision it replaced, holds an approval of the same person on the same pull request for the same line: the same gate, the same decision, the same evidence. A review whose line differs, or that is another person's, still has to be mirrored. A dismissed review counts as an approval nowhere. |
| PRV-5 | A decision's line followed by a carriage return is found, in `decision bind` and in `CK-DECISION-REVIEW`. |
| PRV-6 | Where `decisions` in `kit.yml` is not a mapping, `CK-DECISION-REVIEW` fails and says how it is written, and the other checks run. |
| PRV-7 | With `--json`, `decision bind` prints the entry as JSON whether or not it wrote anything. What it has to say goes to standard error. |

## Acceptance criteria

- **AC-001** (verifies PRV-1): Given a parent whose G7 and whose child's gates are all approved, Then the release check passes; given the same with a contract that is a list, or a rollout order that is a number, Then it fails and names what is wrong.
- **AC-002** (verifies PRV-2): Given a spec whose audit log ends in a line that is not an entry, Then `decision add` ends with 2 and the log is as it was, `decision_add` refuses, and the project is byte for byte what it was. Given an audit log that cannot be added to after the log was written, Then `decision_add` refuses and the log is as it was.
- **AC-003** (verifies PRV-3): Given a record written without `--exception` for a reviewer who wrote the change, Then `record --change --exception` writes it again with the exception; a third run with `--exception` writes nothing. Given that `roles.yml` now gives the gate's role to another person, who approves with the same line while the first approval still stands, Then `record` writes the record again, with that person.
- **AC-004** (verifies PRV-4): Given the review a record names dismissed, a later one by the same person dismissed as well, and a third approving with the same line, Then `CK-APPROVER` and `CK-GATE-MIRROR` both pass and `record --change` writes nothing. Given a fourth review by the same person with the line for other evidence, or a review by another person with the same line, Then `CK-GATE-MIRROR` fails for it.
- **AC-005** (verifies PRV-5): Given an approving review whose text has Windows line ends, Then `decision bind` names it and `CK-DECISION-REVIEW` passes.
- **AC-006** (verifies PRV-6): Given `decisions: required` and `decisions: [required]`, Then `CK-DECISION-REVIEW` fails with a finding and `check` ends without a Python error.
- **AC-007** (verifies PRV-7): Then a second `decision bind --json` prints the same entry as JSON on standard output.

## The second review

The fixes of PRV-1 to PRV-7 were pushed as `5682841`, and GitHub Copilot reviewed the pull request again at 08:21 UTC: the seven findings resolved, one new finding on the fix of PRV-2, and five in code that had not changed, which it says the first review missed. Each held when I read the code.

| # | Finding | Checked |
|---|---|---|
| 8 | Where the audit log is changed and then cannot be added to, `decision_add` puts back the decision log and not the audit log, and still says that nothing was written | Holds: a write that fails part of the way leaves part of a line in the audit log |
| 9 | A second run of the job `mirror-after-merge` writes the records again, with other times in them, and pushes them to the same branch, which GitHub refuses. Where the first run pushed the branch and then failed to open the pull request, no run can open it | Holds. The job pushed a new commit to `agentic/records-<commit>` on every run |
| 10 | `programme: []`, `programme: false` or `programme: 0` is taken for no programme at all, by `CK-PROGRAMME` and by `CK-PROGRAMME-RELEASE` | Holds: both read the entry as true or false |
| 11 | Where the review a record names no longer carries the gate's line, because its text was edited, and the same person approves again with it, `record --change` writes nothing, and `CK-GATE-MIRROR` goes on failing the record | Holds. The test of PRV-3 compared the people and the state of each review, and not its line |
| 12 | Where `decision_log.propose` only adds to what an open question affects, it writes the log without asking the audit log first, as a hand-off does when two tasks ask the same question | Holds |
| 13 | The test of AC-007 of `both-ways-to-record.md` took `gate.md` for right whatever it said about recording after the merge, by an `or` that also exempted the words it was to look for | Holds for the test. `gate.md` does say it |

## Requirements of the second review

| ID | Requirement |
|---|---|
| PRV-8 | Where `decision_add` fails after it began to write, it puts back the decision log and the spec's audit log, each as it was before the call. Where one of them cannot be put back, the answer says which, and does not say that nothing was written. |
| PRV-9 | A run of `mirror-after-merge` writes and pushes the records only where the branch `agentic/records-<commit>` is not on the remote. Where it is, the run keeps it as it is. In both cases the run then opens the pull request for that branch where none, open or closed, exists. So a second run ends well, and one after a run that pushed the branch and failed to open the pull request opens it. |
| PRV-10 | `CK-PROGRAMME` and `CK-PROGRAMME-RELEASE` pass over a spec only where its front matter has no `programme`, or `programme:` has no value at all. Any other value is judged, an empty list, `false` and `0` among them: one that is not a mapping fails, as PRV-8 of `programme-release.md` has it. |
| PRV-11 | `record --change` writes nothing only where each review the record names, or the one that stands for it, is by the person the record names and carries the gate's line for this decision and this evidence. |
| PRV-12 | `decision_log.propose` asks the audit log before it writes the log, whether it adds an entry or only adds to what one affects. |
| PRV-13 | The test of AC-007 of `both-ways-to-record.md` asks every one of the four documents to say "after the merge"; it lets only `gate.md` leave out the link to the design. |

## Acceptance criteria of the second review

- **AC-008** (verifies PRV-8): Given a write that changes the decision log and adds part of a line to the audit log before it fails, Then `decision_add` refuses and both files are byte for byte what they were. Given a file that cannot be put back, Then the answer names it.
- **AC-009** (verifies PRV-9): Run with a fake `gh` and a local repository in place of GitHub, Then a first run pushes the branch and opens one pull request; a second run, in a new clone, pushes nothing and opens none, and ends with 0; and after a first run that pushed the branch and could not open the pull request, the next run opens it.
- **AC-010** (verifies PRV-10): Given `programme: []`, `false` and `0` in a spec whose G7 is approved, Then both checks fail it. Given `programme:` with nothing after it, Then neither judges it.
- **AC-011** (verifies PRV-11): Given the cited review's text edited so that it no longer carries the line, and a new approval of the same person with the line, Then `record --change` writes the record again, naming the new review, and `CK-GATE-MIRROR` passes.
- **AC-012** (verifies PRV-12): Given an open question that a second task asks, and an audit log whose last line is not an entry, Then `propose` refuses and the log is as it was.
- **AC-013** (verifies PRV-13): Then the test asks `gate.md` for "after the merge".

## The third review

GitHub Copilot reviewed the pull request a third time at 08:59 UTC. It began at 08:51, on `5682841`, before `8806022` was pushed, so it did not see the fixes of PRV-8 to PRV-13. It took PRV-8 as resolved and made five findings. Three are met by `8806022` already: the second run of the job that mirrors after the merge (PRV-9), a `programme` entry that is an empty list, `false` or an empty mapping (PRV-10), and a record whose review lost its line (PRV-11). Two were new, and both held.

| # | Finding | Checked |
|---|---|---|
| 14 | After a squash or a rebase merge, the reviewed commit is not in the history of the default branch, and once its branch is deleted no clone that the job or the checks make holds it. The job `mirror-after-merge` writes records that name that commit, and `CK-GATE-RECORD` fails them: "commit … is not in this repository" | Holds. `docs/limits.md` says that records name commits by id and that a squash loses the ids; the job did not ask |
| 15 | Where the last entry of an audit log has no line end, `core.audit_append` writes the next entry on the same line, and the audit log is no longer one entry a line. The check of PRV-2 asks only whether the last line is an entry, so a decision log is written first | Holds. Tried: two entries, one line, which is not JSON |

Not taken from it: that a `programme:` with no value be judged too. PRV-10 passes over it as over no `programme` at all, and AC-010 tests that. It names nothing a release could wait for.

## Requirements of the third review

| ID | Requirement |
|---|---|
| PRV-14 | `connect mirror --merged` records a gate only where the commit its reviews are on is in the history of the merged commit, as it is after a merge with a merge commit. Where it is not, the row says that the pull request was merged without a merge commit, and that a record naming the reviewed commit would fail `CK-GATE-RECORD` on the default branch, and nothing is written. Where the folder is not a git repository, which only tests make, the question is not asked. |
| PRV-15 | `core.audit_append` begins a new line where the audit log's last entry has no line end, so that each entry stays on a line of its own and the chain reads as before. |

## Acceptance criteria of the third review

- **AC-014** (verifies PRV-14): Given a repository in which the reviewed commit is not in the history of the commit the pull request was merged as, Then `connect mirror --merged --write` writes nothing, says why, and ends with 0. Given a merge commit with the reviewed commit as a parent, Then it writes the record, naming the reviewed commit.
- **AC-015** (verifies PRV-15): Given an audit log whose last entry has no line end, Then `decision add` adds an entry on a line of its own, and `CK-AUDIT-CHAIN` passes.

## Sources

1. Pull request 8 of `imatiqul/agentic-spec-kit`: GitHub Copilot's review 6096573548 and its seven comments, its review 6096739551 and its one new comment, and its review 6096865357 and its five comments, read through the GitHub REST API on 2026-11-28.
2. This repository at `4889ef2`, the head of pull request 8, at `5682841`, its head after the first fixes, and at `8806022`, after the second: `checks_map.py`, `decision_log.py`, `checks_gov.py`, `__main__.py`, the MCP server's `tools.py`, and the connect workflow `ci/github-actions.yml`.
