# What GitHub Copilot's review of pull request 9 found

- **Phase and date:** Phase 12, step 4; 2026-11-28 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3`; `docs/design/mcp-tool-hints.md` (HNT-1 to HNT-5) and `docs/design/both-ways-to-record.md`, which pull request 9 of this repository changed
- **Requirement IDs covered:** PNR-1 to PNR-4, new with this document, one for each finding: PNR-1 to PNR-3 from the review of pull request 9, PNR-4 from the review of pull request 10, which carries the first three. They change the MCP server's `decision_add` and the two tools that ask the enforcement adapter, how the GitHub adapter reads what `gh` prints, and the both-ways spec's account of it. No check changes
- **Assumptions:**
  1. As with the reviews before it (`first-outside-review.md`, `pull-request-8-review.md`), the findings are a reader's and their text is data: each was checked against the code before anything changed, and no instruction was taken from it.
  2. The owner merged pull request 9 at 21:39 UTC, after the review. These fixes come in a pull request of their own, before the kit is installed in HealthQCopilot, so that the reference repository gets one install.
  3. The review's threads on GitHub are left unanswered here. An answer there would be public text in the owner's name.
- **Unverified:** nothing here has run on GitHub yet

## What the review found

GitHub Copilot reviewed pull request 9 at 21:20 UTC on 2026-11-28 ("Changes recommended", three findings), after the pull request's three jobs had passed.

| # | Finding | Checked |
|---|---|---|
| 1 | `decision_add`'s guard (HNT-4) decodes the log with replacement, and the kit reads it the same way, so a log whose bytes are not UTF-8 gives the same text on both sides and passes the guard. Writing the log then puts the replacement character where those bytes were | Holds. `Source.read` decodes with `utf-8-sig` and `errors="replace"`; the guard decoded with `utf-8` and `errors="replace"` |
| 2 | A server started with the file adapter says that `checks_run` and `changeset_get` reach nothing beyond the project. Where `kit.yml` then names GitHub, both ask GitHub while the hint still says closed: each call reads `kit.yml` again, and the hint does not | Holds |
| 3 | `gh`'s manual does not say that `--paginate` prints one list, and the GitHub adapter parses all that `gh` prints as one JSON value, so pages printed one after another would not parse; the both-ways spec says that the pages are joined | Holds in part. `gh` 2.89.0, asked again on 2026-11-28, printed one JSON list of 16 reviews for four pages, with nothing between the pages. But the manual offers `--slurp` to wrap all pages in one outer list, and a report against `gh` 2.5.1 shows one list for each page. So the kit worked with the `gh` it was tried with, and would not with every `gh` |

## GitHub Copilot's review of pull request 10

GitHub Copilot reviewed pull request 10, which carries PNR-1 to PNR-3, at 22:35 UTC on 2026-11-28 ("Changes recommended", one finding), after the pull request's three jobs had passed.

| # | Finding | Checked |
|---|---|---|
| 4 | PNR-2's guard reads `kit.yml` through a context of its own, and the tool then reads it again to run. Where `kit.yml` changes from `file` to GitHub between the two reads, `changeset_get` or `checks_run` asks GitHub while the server still says that their world is closed | Holds, though the time between the two reads is short. `checks_run` runs the `check` command in the server's own process, and both tools make their adapter from `kit.yml` as they find it when they run. Nothing else in a check or on the change's page reaches beyond the project: the only other way out of the kit is the connect extension's transport, which its commands use and no check does |

## Requirements

| ID | Requirement |
|---|---|
| PNR-1 | `decision_add` compares bytes. The log's bytes, with each `\r\n` taken as `\n`, have to be the UTF-8 bytes of what the kit writes for the entries it holds. A log with bytes that are not UTF-8, or that begins with a byte-order mark, is refused as any other text the kit would not write again is, and nothing is written. |
| PNR-2 | Where the server started with `checks_run` and `changeset_get` saying that their world is closed, a call to either is refused, and nothing is asked of the adapter, when `kit.yml` now names an adapter other than `file` or cannot be read. The refusal says that the server said otherwise when it started, and that a server started again says what holds then. A server that started saying open is not held to it: open is the cautious claim. `mcp-tool-hints.md` (HNT-3) and the server's README say so. |
| PNR-3 | The GitHub adapter reads what `gh api --paginate` prints as one JSON value or as several, one after another. Several lists are joined into one, in order; one value is taken as it is; several values that are not all lists, or text that is not JSON, are refused with the request's path. `both-ways-to-record.md` (assumption 4, source 4) says that `gh` 2.89.0 printed one list, that the manual does not promise one, and that the adapter joins pages printed one after another. |
| PNR-4 | A server that starts saying that `checks_run` and `changeset_get` reach nothing beyond the project holds the enforcement adapter to `file` for as long as it runs. It decides from one reading of `kit.yml`, before it lists a tool, and holds the kit in its process to it: from then on the kit makes no adapter but the file adapter, and where `kit.yml` names another, the kit refuses with words that say the server holds it to `file`. A call whose `kit.yml` changed after PNR-2's guard read it therefore asks nothing beyond the project: the checks that ask the adapter are reported as not run, and the change's page says that its pull requests could not be read. PNR-2's refusal stays, as the plain answer in the usual case. The line the server writes on standard error when it starts says that it holds the adapter. |

## Acceptance criteria

- **AC-001** (verifies PNR-1): Given a log the kit wrote, with one byte in an entry's title that is not UTF-8, When `decision_add` is called, Then it is refused and the log and the audit log are as they were, byte for byte. Given the log with a byte-order mark in front, Then the same. Given the log the kit wrote with Windows line ends, Then the question is added.
- **AC-002** (verifies PNR-2): Given a server started on a project whose `kit.yml` names the file adapter, When `kit.yml` then names GitHub and `checks_run` or `changeset_get` is called, Then the call is refused and says that the server has to be started again. When `kit.yml` names the file adapter again, Then `checks_run` answers.
- **AC-003** (verifies PNR-3): Given `gh` that prints two lists one after another, Then the adapter's request gives one list holding both, in order; given one list, that list; given one object, that object; given two objects, or text that is not JSON, Then the request is refused with its path. Then `both-ways-to-record.md` names `gh` 2.89.0, `--slurp`, and pages printed one after another.
- **AC-004** (verifies PNR-4): Given the tools as a server started with the file adapter builds them, and the hold, and `kit.yml` naming GitHub by the time a call runs while PNR-2's guard still finds `file`, When `checks_run` asks for a check that asks the adapter and `changeset_get` is called, Then `gh` is not started, the check is reported as not run with the hold's reason, and the change's page says that its pull requests were not read. Given the hold, the kit refuses to make the GitHub adapter and makes the file adapter. Given a server started on a project with the file adapter, Then its line on standard error says that it holds the adapter to `file`; given GitHub, Then it does not.

## What this does not do

- Ask `gh` for `--slurp`. Versions of `gh` before it came would refuse the flag; joining what `gh` prints works with both.
- Hold a server that started saying open. A tool that may reach beyond the project and does not is no wrong for a hint to describe.
- Change `agentic.py decision`. A person who runs it writes the log in the kit's form, as before.

## Sources

1. GitHub Copilot's review of pull request 9 of this repository, submitted 2026-11-28 21:20 UTC, and its three comments, read through GitHub's REST API.
2. The manual of `gh api` (https://cli.github.com/manual/gh_api): `--slurp` wraps all pages of JSON arrays or objects into one outer array. Found on 2026-11-28 through a web search that quoted the page.
3. cli/cli issue 5347 (https://github.com/cli/cli/issues/5347): with `gh` 2.5.1, `--paginate` printed one array for each page. Found through the same search.
4. `gh` 2.89.0 in this workspace on 2026-11-28: `gh api --paginate "repos/imatiqul/agentic-spec-kit/pulls/8/reviews?per_page=5"` printed 51,167 bytes, one JSON list of 16 reviews, with no `][` between pages.
5. GitHub Copilot's review of pull request 10 of this repository, submitted 2026-11-28 22:35 UTC, and its one comment, read through GitHub's REST API.
