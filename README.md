# agentic-spec-kit

> **Status: newest release 0.7.1, published on 2026-12-16.** It installs by name with Spec Kit's own commands, and its tests run on Linux, Windows and macOS. Since 2026-11-27 it has run on one project's live GitHub repository. Not seen yet: a coding agent's runtime running the path guard, and a gate approved by a reviewer who did not also write the change.
> [What's new](docs/whats-new.md) · [Status in detail](docs/status.md) · [Limits](docs/limits.md)

**AI agents do the work. People decide.** agentic-spec-kit adds gates, roles and checks to [GitHub Spec Kit](https://github.com/github/spec-kit). Agents write the spec, the plan, the code and the tests. At each gate the work stops until the people named for it approve, in a pull-request review. Nothing moves on an agent's say-so.

It also treats a change as a change to a system. Each spec knows which data stores, shared components, contracts and other applications it touches, who owns them, and who must approve.

New here? Watch the [five-minute video](https://youtu.be/l3Xegefi2TQ), then [try it](#try-it-in-five-minutes).

## How it works

```mermaid
flowchart LR
    R(["A request"]) --> S["Agents write<br/>the spec"] --> G1{"G1<br/>people decide"}
    G1 --> P["Agents write<br/>the plan"] --> G3{"G3<br/>people decide"}
    G3 --> B["Agents build<br/>and test"] --> G5{"G5<br/>people decide"}
    G5 --> D(["People<br/>release"])
```

- **Agents work in stages.** Each one may write only in its own paths. A reviewing agent starts in a new session, and cannot edit what it reviews.
- **A gate stops the work.** The people listed in `roles.yml` approve it, or send it back, in a pull-request review.
- **Checks run in your pipeline.** Each of the 109 checks tests one rule, such as "the reviewer did not write the change".
- **You choose how much.** Lite has the three gates above. Standard and Regulated have seven, G1 to G7, and Regulated adds a domain pack such as HIPAA.

Every gate, role and check, with diagrams: [How it works](docs/guide/how-it-works.md).

## Try it in five minutes

No project needed. In a clone of this repository:

```bash
python3 -m venv .venv            # on Windows: py -m venv .venv
. .venv/bin/activate             # on Windows: .venv\Scripts\activate
pip install pyyaml
python extensions/agentic/scripts/agentic.py selftest     # every check fails on its broken fixture
python extensions/agentic/scripts/agentic.py demo         # one gate closes, then opens again
```

The demo works in a throwaway project, where a file plays GitHub. Next, run four commands on a sample project: [your first day](docs/guide/first-day.md).

## Put it on your project

You need Spec Kit 1.4.3 or later, Python 3.10 or later with PyYAML, and git. First set the project up for your coding agent: `specify init --integration claude` for Claude Code, or `--integration copilot` for GitHub Copilot. Then, from its root:

```bash
specify extension catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/extensions.json --name agentic-spec-kit --install-allowed
specify preset catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/presets.json --name agentic-spec-kit --install-allowed
specify workflow catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/workflows.json --name agentic-spec-kit
specify workflow step catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/steps.json --name agentic-spec-kit
specify bundle catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/bundles.json --id agentic-spec-kit
specify bundle install agentic-lite        # or agentic-standard, or agentic-regulated
specify extension disable agentic-team     # off and on again: Spec Kit then wires the path guard into the agent's settings,
specify extension enable agentic-team      # which a bundle's install leaves out
python .specify/extensions/agentic/scripts/agentic.py doctor
```

`doctor` tells you whether approvals can be trusted here, and whether the path guard is on. The [install guide](docs/install.md) has the rest, such as `kit.yml`, `roles.yml` and the install from a clone. [Admin setup](docs/admin-setup.md) says what an administrator switches on.

## Find your path

| You are | Your path |
|---|---|
| A developer or software engineer | [Build one task at a time](#developers-and-software-engineers) |
| A QA engineer | [Prove each criterion](#qa-engineers) |
| An engineering manager | [Plan the work, make approvals count](#engineering-managers) |
| A solutions architect | [Check the plan against the system](#solutions-architects) |
| A product owner | [Decide what to build and ship](#product-owners) |
| A team that adopts the kit | [Start with one small change](#teams-that-adopt-the-kit) |

Each path names the skills for its steps in Claude Code or GitHub Copilot. Both tools get the same skills, by the same names: type `/` and the skill's name, or ask in plain words. Below, `agentic.py` stands for `python .specify/extensions/agentic/scripts/agentic.py`, run in your project. Not sure what comes next? Type `/speckit-agentic-guide`, or run `agentic.py report gates`.

### Developers and software engineers

You build: backend, frontend or AI.

**In Claude Code or GitHub Copilot:** `/speckit-agentic-guide` says what comes next, `/speckit-implement` builds the tasks, and `/speckit-agentic-check` runs the checks before you ask for a review.
1. See which tasks can start: `agentic.py work list --spec <spec> --ready`.
2. Work on one task at a time, and change only the files it names. The kit stops a hand-off that changed other files.
3. Name each test after the criterion it proves, as in `test_AC_001_reply_contains_name`. That is how the kit links a test to the spec.
4. Run `agentic.py check` before you ask for a review. Read every `FAIL` and `NOT RUN`, and fix the cause, never the check.
5. When you commit for a task yourself, end the message with `Work-Item: <spec>/<task>`.

At Standard and Regulated you also approve: at G3 when a change touches a component you own, or one next to it, and at G5 when it touches yours. Read next: [your first day](docs/guide/first-day.md) and [the life of one task](docs/guide/workflow.md#1-the-life-of-one-task).

### QA engineers

You approve G4 with the engineering manager, then G5 and G6.

**In Claude Code or GitHub Copilot:** `/speckit-agentic-trace` shows which criteria are proven, `/speckit-agentic-verify` runs an independent check in a new session, and `/speckit-agentic-gate` shows the line you approve with. At Standard and Regulated, `/speckit-agentic-quality-quality` drafts and checks the quality files a spec needs.
1. See whether every acceptance criterion has a passing test: `agentic.py report trace --spec <spec>`.
2. Read what the independent verifier found, under `specs/<spec>/verification/`.
3. Read the one-page brief for your gate, such as `specs/<spec>/briefs/G5.md`.
4. Approve in the pull-request review, with the line that `agentic.py gate --spec <spec> --gate G5` prints, on a line of its own. To send the work back, write `reject` in place of `approve`.

Read next: [what each role looks at](docs/guide/roles.md#what-each-role-is-looking-at).

### Engineering managers

You approve G4: is the work cut into tasks with owners, paths and an order that can run?

**In Claude Code or GitHub Copilot:** `/speckit-agentic-guide` shows where each change stands and who must act next. `/speckit-agentic-doctor` shows what is not enforced yet.
1. See every change and the gate it waits at: `agentic.py report gates`.
2. See one change whole, with its tasks, branches and pull requests: `agentic.py changeset --spec <spec>`.
3. Make approvals count. Your repository's administrator protects the default branch and makes `agentic-checks` a required check ([admin setup](docs/admin-setup.md)). Until then the rules are only convention.
4. Run `agentic.py doctor` to see what is not enforced yet.

Read next: [what happens on a pull request](docs/guide/how-it-works.md#what-happens-on-a-pull-request).

### Solutions architects

You approve G2 with the product owner, then G3: does the plan fit the system?

**In Claude Code or GitHub Copilot:** `/speckit-plan` has the agent write the plan, and `/speckit-agentic-gate` shows the line you approve with. At Standard and Regulated, `/speckit-agentic-system-map` drafts and checks the map, `/speckit-agentic-system-impact` shows what a change reaches and who must approve, and `/speckit-agentic-system-change` drafts a data-change plan.
1. At Standard and Regulated, draft the system map from the code with `agentic.py map discover --write`. Give every component an owner, a tier and a classification, and save it as `system-map/map.yml`.
2. At Standard and Regulated, see what a change touches, how far it reaches, and who else must approve: `agentic.py impact --spec <spec>`.
3. At G3, read `plan.md` and `impact.md`, and any data-change plan or threat model that the change needs.

Read next: [how one change moves](docs/guide/how-it-works.md#how-one-change-moves).

### Product owners

You approve G1, G2 and G7: is this the right thing to build, and is it ready to ship?

**In Claude Code or GitHub Copilot:** `/speckit-specify` has the agent write a spec from your request, and `/speckit-agentic-gate` shows the line you approve with. At Standard and Regulated, `/speckit-agentic-product-shape` finds likely duplicates before G1, and `/speckit-agentic-product-release` updates the living specs after a release.
1. See where each change stands: `agentic.py report gates`.
2. At G1, read the spec and its one-page brief, `specs/<spec>/briefs/G1.md`.
3. At Standard and Regulated, decide each duplicate the kit finds. `agentic.py product duplicates --spec <spec>` lists them, and you record your answer in the spec's `origin.yml`.
4. Approve in the pull-request review, with the line that `agentic.py gate --spec <spec> --gate G1` prints. No agent can do this for you.

Read next: [what each role looks at](docs/guide/roles.md#what-each-role-is-looking-at).

### Teams that adopt the kit

For the person who sets it up, often a tech lead.

**In Claude Code or GitHub Copilot:** in a clone of this repository, `/agentic-spec-kit-try` gives the tour, and `/agentic-spec-kit-install` installs the kit into your project. There, `/speckit-agentic-doctor` says what is not enforced yet, and `/speckit-agentic-adopt` drafts a baseline of the warnings an existing codebase already silences.
1. [Try it](#try-it-in-five-minutes) on the sample, and watch the demo.
2. Pick a profile. **Lite**: three gates, and one approval by any listed role passes each. **Standard**: seven gates, and every listed role approves. **Regulated**: Standard, with a domain pack.
3. [Install it](#put-it-on-your-project), then list your people and their roles in `roles.yml`.
4. Ask your administrator to protect the default branch and require the check `agentic-checks`.
5. Take one small change to its first gate. `/speckit-agentic-guide` tells you each next step.
6. Read [the limits](docs/limits.md) before you rely on it.

Read next: [how it works](docs/guide/how-it-works.md), and [admin setup](docs/admin-setup.md) for your administrator.

The other roles: DevOps and SRE approve G7 with the product owner. Security and Compliance approve G0, the constitution, with the product owner and the solutions architect. They join G3 when a change comes near protected data, and G5 when it touches it. Data owners and Platform join G3 and G5 when a change touches a data store or a shared component. [Who approves what](docs/guide/roles.md#who-approves-what) has the exact rules.

## With Claude Code or GitHub Copilot

- **In a clone of this repository**, ask "Give me the agentic-spec-kit tour." or "Install agentic-spec-kit into my project." In any repository, ask "Review this change independently." These are three skills in [`.claude/skills/`](.claude/skills/), which both tools read.
- **In a project that has the kit**, the install puts the skills in `.claude/skills/` for Claude Code and in `.github/skills/` for GitHub Copilot, under the same names. Documents write a command with dots, as `/speckit.agentic.guide`: that is the skill `/speckit-agentic-guide`.
- **For the agent team**, `agentic.py team init --runtimes claude,copilot` writes the kit's agents for each tool.

Both tools have run the tour, on 2026-11-23. GitHub Copilot has called the MCP server, on 2026-12-01. Neither tool has yet run the kit's commands in a project, loaded the agent files or run the path guard. The details: [Use it with Claude Code or GitHub Copilot](docs/guide/coding-agents.md).

## What's new

- **Release 0.7.1, 2026-12-16.** The path guard holds GitHub Copilot's agents to their own paths, reads a call behind a byte order mark, and finds a Python with PyYAML. `doctor` says whether the guard is on. To move from 0.7.0, run `specify bundle update agentic-<profile>`, then `doctor`.
- **Release 0.7.0, 2026-12-13.** The first release: the kit installs by name.

What each change means for your team: [What's new](docs/whats-new.md). Every change since the start: [the release notes](docs/release-notes.md).

## Before you rely on it

- **Approvals count only where the repository enforces them.** An administrator protects the default branch and makes `agentic-checks` a required check. Without that, the rules are convention.
- **It records and checks. It does not certify.** It does not run your tools: it asks for the record that they ran. It matches words, not meaning.
- **Not seen yet:** a coding agent's runtime running the path guard, and a gate approved by a reviewer who did not also write the change. Nor has it reached Jira, Azure DevOps, ClickUp, Slack, Teams or email live.

[The limits](docs/limits.md) list everything, each with its date.

## Find your way

| You want | Read |
|---|---|
| To install it, configure it, or install it from a clone | [`docs/install.md`](docs/install.md) |
| To move a project to a newer kit | [`docs/upgrade.md`](docs/upgrade.md) |
| To take the kit out again | [`docs/remove.md`](docs/remove.md) |
| To set up the repository so that approvals count | [`docs/admin-setup.md`](docs/admin-setup.md) |
| Every gate, role and check, with diagrams | [`docs/guide/how-it-works.md`](docs/guide/how-it-works.md) |
| Who approves what, exactly | [`docs/guide/roles.md`](docs/guide/roles.md) |
| Your first day, command by command | [`docs/guide/first-day.md`](docs/guide/first-day.md) |
| A task's life, the lanes, and the trace from a line of code | [`docs/guide/workflow.md`](docs/guide/workflow.md) |
| Claude Code, GitHub Copilot and the MCP server | [`docs/guide/coding-agents.md`](docs/guide/coding-agents.md), [`extensions/agentic-mcp/README.md`](extensions/agentic-mcp/README.md) |
| What the kit does not do | [`docs/limits.md`](docs/limits.md) |
| Where each folder and file is | [`docs/where-things-are.md`](docs/where-things-are.md) |
| How far it has come, phase by phase | [`docs/status.md`](docs/status.md) |

## Working on this repository

- Agents never merge, mark a pull request ready, or approve. Changes reach `main` through pull requests that the owner opens and merges.
- No real personal or health data, and no secrets.
- Built on spec-kit `v1.4.3`, and accepts every later release: its pipeline installs it through 1.4.3 and 1.5.0, and on a newer one `doctor` passes with a note ([`docs/design/upstream-releases.md`](docs/design/upstream-releases.md)).

## Licence

MIT. See `LICENSE` and `NOTICE.md`.
