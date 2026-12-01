# The MCP server's setup in a project with work in flight, and who allowed a server

- **Phase and date:** Phase 12, after stage H3 of the live test on HealthQCopilot; 2026-12-01 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3`; `extensions/agentic-team` (AGT-10, AGT-20); `extensions/agentic-mcp/README.md`; `docs/design/mcp-server.md` (MCP-21); `imatiqul/azure-ai-cloud-healthcare`, pull requests 95 to 97
- **Requirement IDs covered:** MSC-1 to MSC-7, new with this document; MSC-6 and MSC-7 were added the same day, after GitHub Copilot's review of pull request 15. They change two checks, `CK-PATH-DIFF` and `CK-TOOL-ALLOWLIST`, and the documents of the MCP server's setup and of what has run against it. MCP-21 and AC-021 of `docs/design/mcp-server.md` change with MSC-5. No other check, no command and no tool of the server changes
- **Assumptions:**
  1. On 2026-12-01 at 02:18 UTC the owner said yes to both changes of the checks, as I had described them: `CK-PATH-DIFF` leaves out the MCP client files that `CK-TOOL-ALLOWLIST` governs, and `reviewed_by` has to name a person in the roles file.
  2. "A person in the roles file" is the `id` of an entry under `people` in `.specify/agentic/roles.yml`, whatever roles that person holds. Which role may allow a server is not asked: the owner did not ask for it, and the kit names no such role today.
  3. `roles.yml` is read where the kit reads it for its other checks: from the base branch where it is there. So a change cannot add a person and name them as the one who allowed a server in the same breath, as a change cannot add a person and have them approve a gate (CK-APPROVER).
  4. MSC-5 is mine, not the owner's. The documents of the server say something that stopped being true on 2026-12-01, and this change touches them. It changes no code.
- **Unverified:** nothing here has run on GitHub. The tests run on the kit's team fixture, on its sample project and on git repositories made for them

## Why

On 2026-11-29 and 2026-12-01 the reference repository took the kit's MCP server as `extensions/agentic-mcp/README.md` says: the allowlist alone, merged as pull request 95, then the two client files, merged as pull request 96 (source 1). Two things showed, and a third ran for the first time.

1. **The kit's own setup failed one of its checks.** `CK-PATH-DIFF` failed on both client files: `.mcp.json changed, and no work item of a spec in flight declares it`, and the same for `.vscode/mcp.json`. In a project where a spec is worked through work items, every file a change touches has to belong to one of them, unless it lies under `specs/`, `.specify/`, `.claude/`, `.github/` or `system-map/`. The client files do not, so pull request 96 failed one more check than `main`, and so did the run of its merge, although both did what the kit asks for. Those files are no work item's: they are a person's decision about the tools agents may use, and `CK-TOOL-ALLOWLIST` reads them, word for word, against the allowlist on the base branch.
2. **The allowlist took any text as the one who allowed a server.** `CK-TOOL-ALLOWLIST` asked only that `reviewed_by` and `reason` be there. It would pass an e-mail address, or the README's placeholder `<person>`, as readily as a person's id. Everywhere else the kit names a person by their id in `roles.yml`: the reviewer of a gate record, the one who decides the fate of a requirement.
3. **A client ran against the server, which its documents say has not happened.** On 2026-12-01, on the owner's Windows machine, VS Code started the server from the reference repository's configuration, and GitHub Copilot called `decision_add` with a question for the decision log of spec 020. The server added it as a proposal of `agentic-mcp`, with a line in the audit log, as the kit says; the owner merged both as pull request 97 (source 3). The server's README still says that no MCP client has been run against it, and that no person has run it on Windows.

## What changes

**`CK-PATH-DIFF` leaves out the files where coding agents read MCP servers**, where `CK-TOOL-ALLOWLIST` runs: in Standard and Regulated. A change to them is judged by `CK-TOOL-ALLOWLIST` instead. A commit that names a work item and changes one of them is still outside the item's paths: an agent at work on a task does not set up its own tools. In Lite, where no check reads those files, `CK-PATH-DIFF` keeps them.

**`CK-TOOL-ALLOWLIST` takes `reviewed_by` only where it names a person of `roles.yml`**, by their id, case aside, as the roles file stands on the base branch. A name that is no person there fails, with the name. Several names may be given as a list; each has to be a person.

**The documents say what has run against the server**, and which of the clients they name have not.

## Requirements

| ID | Requirement |
|---|---|
| MSC-1 | `CK-PATH-DIFF`, where it compares the change as a whole with the work items of the specs in flight, leaves out the files that `CK-TOOL-ALLOWLIST` reads servers from: the eight files it names, and those that `kit.yml` adds under `team.tools.files`. It does so only where `CK-TOOL-ALLOWLIST` runs: in Standard and Regulated, not in Lite. Where it compares a commit that names a work item with that item's paths, nothing changes: such a commit that changes one of those files is outside the item's paths. |
| MSC-2 | `CK-TOOL-ALLOWLIST` fails an allowlist entry whose `reviewed_by` names anyone who is not a person of `roles.yml`: the `id` of an entry under `people`, compared without regard to case. `roles.yml` is read as the kit reads it for its other checks, from the base branch where it is there. `reviewed_by` may be one name or a list of names; each has to be a person. The finding names the server and the name, and says that the person who allowed a server is named by their id in `roles.yml`. An entry with no `reviewed_by` or no `reason` fails as before. |
| MSC-3 | The setup command of the MCP server, its README and the comment of the allowlist's skeleton say that `reviewed_by` is the id under which the person is listed in `roles.yml`. `docs/limits.md` says what the kit still does not ask: which role a person must hold to allow a server, and whether the person named is the one who reviewed it. |
| MSC-4 | `docs/limits.md` and the release notes say what the reference repository showed: its two client files failed `CK-PATH-DIFF` on pull request 96 and on the run of its merge, and the allowlist check took any text under `reviewed_by`. |
| MSC-5 | The README of the MCP server, the kit's README and `docs/limits.md` say what ran against the server on 2026-12-01: GitHub Copilot, in VS Code on Windows, called `decision_add` against the reference repository, and the server added a question to a spec's decision log as the kit says. They no longer say that no client has been run against the server, or that no person has run it on Windows. They say that Claude Code and Cursor have not been run against it. MCP-21 and AC-021 of `docs/design/mcp-server.md` ask for this in place of what they asked. |

## Acceptance criteria

- **AC-001** (verifies MSC-1): Given the team's fixture, at Standard and at Regulated, with a spec in flight worked through work items, When the change as a whole holds each of the eight files `CK-TOOL-ALLOWLIST` reads, a file that `kit.yml` adds under `team.tools.files`, and one file of no work item, Then `CK-PATH-DIFF` fails on that one file and on none of the others.
- **AC-002** (verifies MSC-1): Given the same change at Lite, Then `CK-PATH-DIFF` fails on `.mcp.json` too. Given a commit that names a work item and changes `.mcp.json`, at Standard, Then `CK-PATH-DIFF` says that it changed `.mcp.json` outside the item's paths.
- **AC-003** (verifies MSC-2): Given an allowlist entry, When its `reviewed_by` is the id of a person of `roles.yml`, also in another case, or a list of such ids, Then `CK-TOOL-ALLOWLIST` passes it. When it is an e-mail address, the placeholder `<person>`, a name under no entry of `people`, or a list that holds one such name, Then the check fails, and the finding names the server and the name.
- **AC-004** (verifies MSC-2): Given a base branch whose `roles.yml` does not list a person, and a change that adds them there and names them under `reviewed_by` of the allowlist it brings, Then `CK-TOOL-ALLOWLIST` fails the entry; and it passes where the base branch lists them.
- **AC-005** (verifies MSC-3, MSC-4): Then the setup command and the README of the MCP server, and the comment of the allowlist's skeleton, say that `reviewed_by` is an id in `roles.yml`; and `docs/limits.md` says that the role is not asked, and what the reference repository showed.
- **AC-006** (verifies MSC-5): Then the README of the MCP server no longer says that no MCP client has been run against it, or that only the kit's own tests have started it on Windows; it, the kit's README and `docs/limits.md` say that GitHub Copilot in VS Code called `decision_add` on Windows on 2026-12-01, and that Claude Code has not been run against the server.

## Added the same day, after GitHub Copilot's review of pull request 15

GitHub Copilot reviewed this change on 2026-12-01 at 03:28 UTC and found two faults in it (source 4).

1. **A name that is no person could reach the base branch, and then block the change that mends it.** Where the base branch has an allowlist, `CK-TOOL-ALLOWLIST` read the allowlist from there alone, the names under `reviewed_by` with it. So a change that adds an entry for a server no client starts yet, the first of the two steps the server's README asks for, was never asked who allowed it. Once merged, the entry was on the base branch, and every later run failed on it: the change that brings the server's client files, and the change that puts a person's id in its place, whose own allowlist was never read.
2. **A file that `kit.yml` adds under `team.tools.files` counted only in the spelling git gives a changed file.** Written as `./tools/agents-mcp.json`, `CK-TOOL-ALLOWLIST` read it, and `CK-PATH-DIFF` still failed on `tools/agents-mcp.json`, the name git gave it.

| ID | Requirement |
|---|---|
| MSC-6 | `CK-TOOL-ALLOWLIST` judges the allowlist as the change brings it: that it is a mapping with its schema, that each entry has a name, a `reviewed_by` and a `reason`, and that each name under `reviewed_by` is a person of `roles.yml` (MSC-2). Which servers may run, and how each is launched, is still read from the allowlist on the base branch where it has one (AGT-20). So an entry whose `reviewed_by` names no person fails on the change that brings it, even where no client starts that server yet; and a change that puts a person in place of such a name on the base branch passes. |
| MSC-7 | The files that `kit.yml` adds under `team.tools.files` are paths from the project's root, taken in the form git gives a changed file: a leading `./`, a `\` between parts and a doubled `/` do not count. `CK-TOOL-ALLOWLIST` reads them so, and `CK-PATH-DIFF` leaves them out so (MSC-1). |

- **AC-007** (verifies MSC-6): Given a base branch with an allowlist, When a change adds an entry whose `reviewed_by` names no person, for a server that no client starts, Then `CK-TOOL-ALLOWLIST` fails it and names the server and the name. Given a base branch whose entry names no person, When a change puts a person's id in its place, Then the check passes. Given a change that adds a server and its entry together, Then the server is still not on the allowlist.
- **AC-008** (verifies MSC-7): Given `team.tools.files` that names `./tools/agents-mcp.json`, or `tools\agents-mcp.json`, Then `CK-PATH-DIFF` leaves out `tools/agents-mcp.json` in a change with a spec in flight, and `CK-TOOL-ALLOWLIST` reads the servers that file names, under that name.

Where the allowlist on the base branch cannot be read, no server may run, as before: a configured server fails until the change that mends that file is merged. MSC-6 does not change that.

## What this does not do

- It does not ask which role allows a server. Any person of `roles.yml` may be named.
- It does not tell whether the person named reviewed the server. The allowlist is a file, and the name in it is what the change says; the review of the change that brings it is where a person shows that they allowed it.
- It does not leave out files of an agent's configuration other than those `CK-TOOL-ALLOWLIST` reads.
- It does not change `CK-TOUCH`, which still notes that the client files are on no node of the system map.
- It does not say what GitHub Copilot got from the server's other tools on 2026-12-01. Only its call to `decision_add`, and what that wrote, were looked at.

## Decisions made here that are the owner's to change

1. The client files are left out only where `CK-TOOL-ALLOWLIST` runs. In Lite, `CK-PATH-DIFF` still fails a change that adds `.mcp.json` while a spec is worked through work items, since nothing else reads the file there.
2. A commit for a work item that changes a client file is still outside the item's paths.

## Sources

1. `imatiqul/azure-ai-cloud-healthcare`: pull requests 95 and 96, merged on 2026-11-29 at 22:56 UTC and on 2026-12-01 at 01:33 UTC, and the runs of `agentic-checks` on pull request 96 (46324600758) and on `main` after its merge (46554350789), read through the GitHub REST API on 2026-12-01.
2. This repository at `eee22a0`: `extensions/agentic-team/scripts/agentic_kit_team/checks_team.py` (`CK-PATH-DIFF`, `EXEMPT`) and `tools.py` (`CK-TOOL-ALLOWLIST`, `CONFIG_FILES`), `extensions/agentic-mcp/README.md`, `extensions/agentic-mcp/commands/setup.md` and `docs/design/mcp-server.md` (MCP-21, AC-021).
3. The reference repository's pull request 97, read through the GitHub REST API on 2026-12-01: the entry D-002 of `specs/020-repository-hygiene/decision-log.yml`, proposed by `agentic-mcp`, and the line of the audit log written with it at 02:01:23 UTC. And what the owner pasted from his machine that day: the log of VS Code, in which the server was running from 01:36 UTC, and the answer of GitHub Copilot, which named the entry it had added.
4. GitHub Copilot's review of this repository's pull request 15, at `01e42a1`: its threads 4748868274 and 4748868316, read through the GitHub REST API on 2026-12-01.
