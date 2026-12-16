# A short README, with a path for each role

- **Phase and date:** Phase 13, after release 0.7.1; 2026-12-16 (UTC)
- **Upstream and reference:** the kit's `main` at `dc4a0be`, where the README is 616 lines and 76,755 bytes long; `docs/install.md`, `docs/guide/roles.md` and the kit's commands as that commit has them
- **Requirement IDs covered:** RBR-1 to RBR-8, new with this document. They replace RFT-1 and RFT-3 of `docs/design/readme-for-teams.md`, and move what RFT-2 and RFT-4 put in the README. No code, no check and no file of a release changes
- **Assumptions:**
  1. On 2026-12-16 the owner asked to "update/reorganize README file so that any developers/software engineers/qa engineers/engineer managers/solutions architects/product owners/teams can quickly start and self-drive guide for them in a simple words and shorten humanize". The agent read that as: a short README in plain words; a way to try the kit and a way to install it, each in a few lines; and for each of those roles a path that a person can follow alone. It told the owner that reading before it built anything.
  2. Shorter means that the README keeps less, not that the kit's documents say less. The long sections leave the README word for word, for documents of their own, and the README points to them.
  3. While this was being built, at 23:22 UTC on 2026-12-16, the owner asked to remove "pre-alpha" and "Do not rely on it for real work". They leave every place that stated them as the kit's label today. Records that quote them as they were, such as the release notes, the phase reports and `docs/design/readme-for-teams.md`, keep them.
  4. The other roles that the kit names, DevOps and SRE, Security and Compliance, and the owners of data and of shared components, get one sentence each, and a link to the guide of roles.
- **Unverified:** whether a person in each role finds the path enough to start alone: nobody has walked one. How GitHub shows the new README and the moved documents: they are not pushed. The links to headings are held by the rule that GitHub's own rendering followed for the 119 headings of six documents on 2026-12-16 (`docs/design/readme-for-teams.md`, and the release notes of that day).

## Why

1. **The README is too long to start from.** It is 616 lines. A person who wants to try the kit, or to know what their role does with it, has to find that among four diagrams, a table of every folder, and the history of each phase.
2. **It is written for a reader who already knows the kit.** Its sentences are long, and most sections assume the words of the others.
3. **A role has no path.** The table "What you do, by role" says which gates a role approves, and the command to start with. It does not say what to do first, next, and where to read on.

## What changes

The README becomes a short page in plain words: what the kit is, one picture of how it works, a way to try it in five minutes, the lines that install it, and a path for each role. Each long section moves, word for word, to a document of its own under `docs/`, and the README's map of documents points to each.

## Requirements

| ID | Requirement |
|---|---|
| RBR-1 | The README is at most 200 lines and 18,000 bytes long, and no sentence of its prose has more than 40 words. Prose is what is not in a code block, a table or the diagram. |
| RBR-2 | Its status block says, with dates: the newest release and when it was published; that it installs by name, and the three systems its tests run on; that it has run on one project's live GitHub repository since 2026-11-27; and the two things that matter most and have not been seen: a coding agent's runtime running the path guard, and a gate approved by a reviewer who did not also write the change. It links "What's new", the status in detail and the limits. It does not say "pre-alpha" or "Do not rely on it for real work". |
| RBR-3 | "Try it in five minutes" gives the lines that run the self-test and the demo in a clone of the repository. "Put it on your project" names what a project needs, and gives the lines that install the kit by name and wire the path guard, as `docs/install.md` writes them, then `doctor`. |
| RBR-4 | "Find your path" has a path for developers and software engineers, QA engineers, engineering managers, solutions architects, product owners, and a team that adopts the kit. Each path says which gates that role approves, where it approves any, gives numbered steps with the commands to run, and links what to read next. One sentence each names the gates of DevOps and SRE, Security and Compliance, and the owners of data and shared components. |
| RBR-5 | The README also says, briefly: how to use the kit with Claude Code or GitHub Copilot; what is new; what to know before relying on it; and where each document is, in a table. It keeps the working rules of the repository and the licence. |
| RBR-6 | The README's long sections move, word for word, to six documents: "What's new" to `docs/whats-new.md`; "The kit in four diagrams" with "Words used here", "How one change moves", "What happens on a pull request", "Who does what" with "A worked example", "What you do, by role", "One change, seen whole", "What the kit refuses, and where it stops" and "More diagrams" to `docs/guide/how-it-works.md`, in that order; "Use it with Claude Code or GitHub Copilot" to `docs/guide/coding-agents.md`; "Try it" and "Your first day" to `docs/guide/first-day.md`; "Where things are" to `docs/where-things-are.md`; "Status in detail", "Progress", "Release slices" and "Working rules for this repository" to `docs/status.md`. Only their links change, so that each reaches the same file and heading from its new place, and the two sentences of RBR-7 that stated the labels. Each document says at its top that it was part of the README until 2026-12-16. The table "Start here" is replaced by the README's paths and its map. |
| RBR-7 | The documents that named a moved section of the README name its new place: `docs/guide/workflow.md`, `docs/install.md` and the skill `agentic-spec-kit-try`. `docs/design/readme-for-teams.md` says which of its requirements this one replaces. The labels "pre-alpha" and "Do not rely on it for real work" leave the places that stated them as the kit's label: a sentence of "The kit in four diagrams" and one of "Status in detail", in their new documents, and the skills `agentic-spec-kit-install` and `agentic-spec-kit-try`, which point to what has not been seen instead. The approved constitutions under `examples/healthq/` stay as they are. |
| RBR-8 | A test holds RBR-1 to RBR-7, and every link of the README and of the six documents to a file and to a heading of the repository. The tests that held a sentence of a moved section read it in the document where it now is. |

## How we will know

- **AC-001** (verifies RBR-1): Then the README has at most 200 lines and 18,000 bytes, and each sentence of its prose at most 40 words.
- **AC-002** (verifies RBR-2): Then the status block holds the sentences of RBR-2, links `docs/whats-new.md`, `docs/status.md` and `docs/limits.md`, and says neither "pre-alpha" nor "for real work".
- **AC-003** (verifies RBR-3): Then each `specify` line of the README's install block is a line of the block in `docs/install.md` under "Install by name", in the same order, with none of that block's lines left out before its last line that wires the guard; the block ends with `doctor`; and the README's try block runs `selftest` and `demo`.
- **AC-004** (verifies RBR-4): Then "Find your path" has the six paths, in that order, each with numbered steps, at least one command and a link to read next; its table links each; and the gates it names for each role are the ones `docs/guide/roles.md` names.
- **AC-005** (verifies RBR-5): Then the README has its sections in the order of RBR-3 to RBR-5, and the working rules and the licence.
- **AC-006** (verifies RBR-6): Then each moved section is a heading of its new document, in the order RBR-6 lists them; none is a heading of the README but "What's new", which the README keeps short and without the moved section's sentences; each document says it was part of the README until 2026-12-16; and a sentence of each moved section stands in its new document.
- **AC-007** (verifies RBR-7): Then `docs/guide/workflow.md`, `docs/install.md` and the skill name the new places, and none of them names a moved section as the README's; `docs/design/readme-for-teams.md` names RBR-2 and RBR-4 as what replaces RFT-1 and RFT-3; and neither label stands in the README, the guides, the six documents or the skills.
- **AC-008** (verifies RBR-8): Then every link of the README and of the six documents that is not an address on the web reaches a file of the repository, and a heading of it where it names one.

## What this does not do

- **It does not change what the kit does.** No code, no check, no command and no file of a release changes.
- **It does not rewrite the moved sections.** They keep their words. Only the README is new.
- **It does not change the approved records.** The constitutions under `examples/healthq/` say that an approval was recorded "in the README's progress table". That table is now in `docs/status.md`, which says so at its top.
- **It does not make the paths true for every project.** They name the defaults; `kit.yml` can change the approvers.

## Decisions made here that are the owner's to change

1. **Six documents, not one.** Each moved section went where a reader of that subject looks for it: the guides under `docs/guide/`, the rest under `docs/`.
2. **The limits on length.** 200 lines, 18,000 bytes and 40 words a sentence keep the README short; the test holds them.
3. **The order of the paths.** The roles that build come first, the ones that decide after, and a team that adopts the kit last.

## Sources

1. The README, `docs/install.md` ("Install by name"), `docs/guide/roles.md`, `docs/guide/workflow.md`, the skill `agentic-spec-kit-try` and the command `guide`, as `dc4a0be` has them, read on 2026-12-16 between 23:04 and 23:30 UTC.
2. The kit's parser, `agentic.py --help` and the help of `work`, `map`, `report`, `brief`, `product` and `team`, at `dc4a0be`, for each command the paths name.
