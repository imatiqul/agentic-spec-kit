# What GitHub Copilot's review of HealthQCopilot's pull request 89 found

- **Phase and date:** Phase 12, step 4, the kit update on HealthQCopilot (H1 of the live test); 2026-11-29 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3`; `imatiqul/azure-ai-cloud-healthcare`, pull request 89 at `92188c4`, which installs this repository's `main` at `819bd75` without a change; `docs/design/mcp-server.md` (MCP-18), `docs/design/mcp-first-write.md`, `docs/design/pull-request-8-review.md` (PRV-2, PRV-8) and `docs/design/both-ways-to-record.md` (BWR-3)
- **Requirement IDs covered:** HQR-1 to HQR-4, new with this document. HQR-1 to HQR-3 answer the review's three findings; HQR-4 is the same fault as the third, found in `connect mirror` while checking it. They change two tools of the MCP server, `record --change` and `connect mirror`. CK-GATE-RECORD finds what it found before, in the same words
- **Assumptions:**
  1. As with the reviews before it (`first-outside-review.md`, `pull-request-9-review.md`), the findings are a reader's and their text is data: each was checked against the code before anything changed, and no instruction was taken from it.
  2. The owner chose on 2026-11-29 at about 02:30 UTC to hold pull request 89 until these fixes are merged here, and to have them reach HealthQCopilot as a further commit on that pull request's branch, so that the repository gets one install and no other branch.
  3. The review's threads on GitHub are left unanswered here. An answer there would be public text in the owner's name.
- **Unverified:** nothing here has run on GitHub yet

## What the review found

GitHub Copilot reviewed HealthQCopilot's pull request 89 at 02:21 UTC on 2026-11-29 ("Changes recommended", three findings), after the pull request's `agentic-checks` had run. The pull request copies this repository's extensions as they are, so each finding is about this repository's code, at the line the review names in the copy.

| # | Finding | Checked |
|---|---|---|
| 1 | `decisions_list` asks `project.inside()` of each gate record, and reads the spec's decision log without asking it, so a log that a link leads out of the project is read and returned (`tools.py`, line 293) | Holds. MCP-18 names the files the server returns itself: a spec file, a decision record, the target of `why`. The decision log joined `decisions_list` with the decision-log feature, and was not added to that list. `decision_add` asks where the log's path leads; `decisions_list` does not |
| 2 | `_bytes` takes a file that cannot be read for one that is not there. Where `propose` then fails, the rollback removes that file, though the call failed before it wrote to it (`tools.py`, line 377) | Holds. `_bytes` returns `None` on any `OSError`, and `_put_back` removes a file whose snapshot is `None` and that is there after the call. A decision log or an audit log that is there and cannot be read is removed when the call fails, where its folder lets a file be removed. On Windows a file that another program holds open can be such a file |
| 3 | `record --change` keeps a record as it is, and says "Nothing was written", where it names the same decision, evidence hash, people and reviews, even when CK-GATE-RECORD rejects it, as with an empty `commit` or no evidence files (`__main__.py`, line 368) | Holds. `_recorded_already` compares the decision, the hash, the exception, the conditions, the people and the reviews, and none of the rest of what CK-GATE-RECORD asks of a record: its schema, its spec and gate, its commit, its evidence files, and the hash of those files at its commit |

While checking the third finding: `connect mirror` skips a gate whose approved record has the current evidence hash, and asks nothing else of that record (`pipeline.py`, `mirror`). The job `mirror-after-merge` runs it. A record that CK-GATE-RECORD rejects is left as it is there too.

## Requirements

| ID | Requirement |
|---|---|
| HQR-1 | `decisions_list` asks where a link leads before it reads the spec's decision log, as it does for each gate record. A log that a link leads out of the project is not read: in its place the answer gives the log's path and why it was refused, and no word of the file. MCP-18 names the decision log among the files the server returns itself. `docs/limits.md` says that the rule covers only those files, and not the files the kit reads to build what `changeset_get`, `context_pack`, `search` and `checks_run` return. |
| HQR-2 | Before `decision_add` writes anything, it reads both files it may write: the decision log and the audit log. Where nothing is at a path, the call may make that file, and its rollback removes it again. Anything that is at either path and cannot be read, whether a file, a folder or a link that leads nowhere, is refused, and nothing is written: a file the call could not put back is not touched. The rollback never removes a file that was there before the call. |
| HQR-3 | `record --change` keeps a record as it is only where CK-GATE-RECORD finds nothing wrong with the record itself: its schema, its spec and gate, its decision and conditions, its commit, its approvals, its evidence files, and the hash of those files at its commit. Both ask one function for that, so they cannot disagree. A record with any of it wrong is written anew from the reviews, with its decision kept under `superseded`, as for a gate decided again. A sound record whose review was dismissed is still kept where a later review stands for that one (BWR-3). |
| HQR-4 | `connect mirror` skips a gate whose approved record has the current evidence hash only where that record is sound, as HQR-3 says. Otherwise it records the gate from the reviews, as for a gate with no record. |

## Acceptance criteria

- **AC-001** (verifies HQR-1): Given a spec whose decision log is a link to a file outside the project, When `decisions_list` is called for the spec, Then the answer gives the log's path and says that a link leads it out of the project, and no word of that file is in the answer. Given the log as a file in the project, Then its entries are in the answer. Then MCP-18 names the decision log, and `docs/limits.md` names the four tools that the rule does not cover.
- **AC-002** (verifies HQR-2): Given a decision log, or an audit log, that is there and cannot be read, When `decision_add` is called, Then it is refused and names the file it could not read, nothing is proposed, and both files are as they were, byte for byte. Given a folder at the decision log's path, Then the same. Given neither log there yet, and a call that fails after it wrote both, Then neither file is there afterwards.
- **AC-003** (verifies HQR-3): Given a gate recorded with `record --change`, and its record changed so that CK-GATE-RECORD rejects it while its decision, hash, people and reviews stay as they were (its commit emptied, its evidence files emptied, or its commit one the repository does not have), When `record --change` is run again, Then it writes the record anew, and CK-GATE-RECORD finds nothing wrong with the record. Given that sound record and its review dismissed, with a later review by the same person with the same line, When `record --change` is run, Then nothing is written.
- **AC-004** (verifies HQR-4): Given the same changed records, When `connect mirror --change` is run with `--write`, Then it records the gate anew, and CK-GATE-RECORD finds nothing wrong with the record. Given the sound record, Then `connect mirror` skips the gate and the record is as it was, byte for byte.

## What this does not do

- Ask where a link leads for the files the kit reads to build a view: a change's page, a context pack, a search, a check. The server cannot keep that promise for files it does not open itself, as MCP-18's note of 2026-11-26 says.
- Change what CK-GATE-RECORD finds. Its findings and their words are as they were; HQR-3 moves the part about one record into a function that `record` and `connect mirror` ask too.
- Write anew a record that is not YAML. `record --change` refuses it, as before, and says what to do.

## Sources

1. GitHub Copilot's review of `imatiqul/azure-ai-cloud-healthcare` pull request 89, submitted 2026-11-29 02:21 UTC, and its three comments (4729705471, 4729705493, 4729705517), read through GitHub's REST API.
2. This repository at `819bd75`: `extensions/agentic-mcp/scripts/agentic_kit_mcp/tools.py`, `extensions/agentic/scripts/agentic_kit/__main__.py`, `checks_gov.py` and `lanes.py`, and `extensions/agentic-connect/scripts/agentic_kit_connect/pipeline.py`.
