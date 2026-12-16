# The README for teams: what is new, first

- **Phase and date:** Phase 13, after release 0.7.1; 2026-12-16 (UTC)
- **Upstream and reference:** the kit's `main` at `bf4ef26`; `docs/release-notes.md`, `docs/limits.md`, `docs/install.md`, `docs/upgrade.md`, `docs/remove.md` and `docs/design/first-gate-on-github.md` as that commit has them, which the README's new lines sum up; release 0.7.1, published on 2026-12-16
- **Requirement IDs covered:** RFT-1 to RFT-5, new with this document. They change the README and add a test of it. No code, no check and no file of a release changes
- **Since 2026-12-16:** RFT-1 and RFT-3 are replaced by RBR-2 and RBR-4 of `docs/design/readme-by-role.md`, which makes the README short; the same day the owner took away the labels "pre-alpha" and "Do not rely on it for real work", which RFT-1 had kept. The section of RFT-2 and the sentences of RFT-4 moved with their sections, word for word, to `docs/whats-new.md`, `docs/guide/how-it-works.md` and `docs/status.md`, and their test reads them there
- **Assumptions:**
  1. On 2026-12-16 the owner asked: "Update agentic-spec-kit README with details first for recent changes so that it will be helpful for any software engineering teams". The agent read that as: a section on what is new, with its details, near the top of the README, written for a team that is deciding whether and how to use the kit; and the README's status brought up to what is true now, since a team reads that first. It told the owner that reading before it built anything.
  2. The rest of the README stays as it is, except sentences that say of today what stopped being true: a team that reads them is misled.
  3. The status block keeps the owner's words "pre-alpha" and "Do not rely on it for real work". They are his to change.
  4. Each point of the new section says what a document of `bf4ef26` says, in fewer words. Where the two differ, the document is right, and the point is to be mended.
- **Unverified:** how GitHub shows the new section, and whether its links to headings work there, is taken from the rule by which GitHub names a heading's anchor, and was not seen on GitHub: the test holds each link to a heading of its file by that rule. Whether `/speckit.agentic.doctor` shows the guard's lines when a coding agent runs it: no agent has run it. Whether a team finds the section helpful is not known.

## Why

1. **The README's status says what was true on 2026-11-26.** Its first lines count 107 checks and say that the kit "has never been run against a live GitHub repository, a live tracker or a chat service". Since 2026-11-27 the kit's pipeline has run on the reference repository, and two gates of a spec were approved there that day (`docs/design/first-gate-on-github.md`). There are 109 checks. Two releases are published, the newest on 2026-12-16. Three more places in the README say that no pull request on a live GitHub repository has been read, that the gate's path has not run on one, or that nothing has.
2. **What changed for a team is spread over the release notes.** From "the first release, recorded" to "release 0.7.1 published, recorded" they have eleven sections, each written as the work went. A team that wants to know what release 0.7.1 changes for it, and what to do about it, has to read them all.
3. **What has not been seen is at the end of the limits.** The README's status names some of it, and some of that has since happened. The limits' "Never run" names the rest.
4. **The README does not name the path guard.** Release 0.7.1 changed the guard more than anything else, and a team that works with a coding agent has to know whether it is on.

## What changes

The README begins with a status block that says where the kit stands today, with its dates. A section "What's new" follows the opening paragraphs, before "Start here": what release 0.7.1 changed, for which teams, what a team does about it, and what ran; what came between the two releases; what release 0.7.0 brought; and what has not been seen yet. "Start here" points to it, and to the line that shows whether the path guard is on. Four sentences that say of today that nothing ran on a live GitHub repository say since when that is no longer so.

## Requirements

| ID | Requirement |
|---|---|
| RFT-1 | The status block at the top of the README says, with dates: the newest release and when it was published; that the kit installs by name; the number of checks, and that its tests run on Linux, Windows and macOS; that since 2026-11-27 it has run on one project's live GitHub repository, where its pipeline runs and two gates of a spec were approved in a pull-request review; and what has not been seen yet: a coding agent's runtime running the path guard, a gate approved by a reviewer who did not also write the change, and a tracker other than GitHub, or a chat or mail service, reached by the kit live. It keeps "pre-alpha" and "Do not rely on it for real work", and points to "What's new", "Status in detail" and `docs/limits.md`. |
| RFT-2 | A section "What's new" is the first after the README's opening paragraphs, before "Start here". Newest first, it has four parts. Release 0.7.1: what the path guard is, what changed in it and for whom, what still passes it unjudged, what changed for a team that publishes or lists bundles, how a project moves from release 0.7.0, what PowerShell does with the guard's refusal on Windows and which runtime then stops the write, and what ran. Between the two releases: the removal guide, the two lines that wire the path guard, the line that shows whether it is on, and the release check. Release 0.7.0: installing by name, what adding the kit's catalogs changes, holding a project to one release, GitHub's limit on requests, one version, and checksums. Not seen yet, with its date: a coding agent's runtime running the guard, a gate approved by a reviewer who did not also write the change, the trackers, chat and mail services against their live services, the pipeline files for Azure Pipelines and GitLab CI in those systems, a person installing the kit on a Windows machine of their own, and an update by name against GitHub on Windows or macOS. Each part links to the documents that have the details. |
| RFT-3 | "Start here" has a row for what changed lately, which points to "What's new", and a row for making sure the path guard is on in a project, which points to section 3 of `docs/install.md`, to `doctor` and to `/speckit.agentic.doctor`. |
| RFT-4 | The README no longer says of today that no pull request on a live GitHub repository has been read, that the gate's path has not run on one, or that nothing has run against one. Each of the four places says since when that is no longer so, and what has still not been seen. |
| RFT-5 | A test holds RFT-1 to RFT-4. It also holds every link in the status block, in "What's new" and in the two rows of RFT-3 to a file of the repository, and every link to a heading to a heading of that file, by the rule GitHub uses to name a heading's anchor. |

## How we will know

- **AC-001** (verifies RFT-1): Then the README's status block names release 0.7.1 and 2026-12-16, installing by name, 109 checks, the three systems, the live GitHub repository since 2026-11-27 and the two gates approved there, and the three things not seen yet; keeps "pre-alpha" and "Do not rely on it for real work"; and links "What's new", "Status in detail" and `docs/limits.md`. It no longer counts 107 checks, and no longer says that the kit has never run against a live GitHub repository.
- **AC-002** (verifies RFT-2): Then "## What's new" is the first section after the opening paragraphs, and "## Start here" the next; its parts come in the order of RFT-2; each part holds the sentences that say what RFT-2 asks of it; and what a part says that a document has, that document has: the limits, a call that is no JSON and PowerShell's 1 under the Local harness; the upgrade guide, the four cache folders and the MCP server's update; the install guide, five catalog lines, the two lines that wire the guard, a release named in the catalog lines, and the check line for bash and for PowerShell; and the release check's workflow, its two ways to start.
- **AC-003** (verifies RFT-3): Then the first row of "Start here" after the video points to `#whats-new`, and a row names the path guard and points to `docs/install.md#3-check`, to `doctor` and to `/speckit.agentic.doctor`.
- **AC-004** (verifies RFT-4): Then the README holds the four sentences in their new form, and none of the old: "no pull request on a live GitHub repository has been read", "Not yet run on a live GitHub repository.", "This path has not been run against a live GitHub repository." and "Nothing has been run against a live GitHub repository or a live tracker or chat service yet."
- **AC-005** (verifies RFT-5): Then every link in the status block, in "What's new" and in the two rows of RFT-3 that is not an address on the web names a file of the repository, and every link to a heading names a heading of its file. Given a page with a link to a file that does not exist, a link to a heading that does not exist and a link to a file outside the repository, Then the test's helper names all three; Given a page whose links all reach, Then it names none; and Given headings in a code block, Then they are not headings to it.

## What this does not do

- **It does not change what the kit does.** No code, no check, no command and no file of a release changes.
- **It does not change the kit's label.** "pre-alpha" and "Do not rely on it for real work" stay until the owner says otherwise.
- **It does not shorten "Status in detail" or "Progress".** They are a history, and each of their sentences carries its day; only the one that said of today that nothing ran on a live GitHub repository changes.
- **It does not keep itself up to date.** The next release needs its own part in "What's new", written with that release; nothing adds it.
- **It does not repeat the documents.** Each point says what changed and links to the document that says how.

## Decisions made here that are the owner's to change

1. **"What's new" is in the README, near its top.** The release notes stay the full record; the README's section sums up what matters to a team.
2. **Newest first, by release.** What came between the two releases has a part of its own, since a release does not install documents and scripts.
3. **"Not seen yet" is in the README as well as in the limits.** A team should meet it before it relies on the kit, and not at the end of a long page.

## Sources

1. The README, `docs/release-notes.md` (the sections from "Changed on 2026-12-13: the first release, recorded" to "Changed on 2026-12-16: release 0.7.1 published, recorded"), `docs/limits.md` ("A release that installs by name, 2026-12-07", "Found by the first runs on GitHub, 2026-11-27", "Found by the first gate on GitHub, 2026-11-27" and "Never run"), `docs/install.md` ("Install by name" and "3. Check"), `docs/upgrade.md` ("From a release, by name"), `docs/remove.md`, `docs/design/first-gate-on-github.md` and `.github/workflows/release-check.yml`, as `bf4ef26` has them, read on 2026-12-16 between 19:47 and 20:20 UTC.
2. GitHub's rule for a heading's anchor, as the README's own links to headings already use it, for example `#status-in-detail` and `docs/guide/workflow.md#1-the-life-of-one-task`: the heading's text in lower case, every character that is not a letter, a digit, a space, a hyphen or an underscore left out, and each space written as a hyphen; a second heading with the same anchor gets `-1`, a third `-2`. Not seen on GitHub for the new section.
