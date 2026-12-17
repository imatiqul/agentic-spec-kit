# How it works

Every gate, role and check of the kit, with diagrams, and what the kit refuses. Until 2026-12-16 this was part of the [README](../../README.md).

## The kit in four diagrams

The rest of this page explains the kit with four diagrams. Read them in order.

1. [How one change moves](#how-one-change-moves): the stages of work, the gates between them, and who approves each gate.
2. [What happens on a pull request](#what-happens-on-a-pull-request): how an approval is given, and what makes it count.
3. [Who does what](#who-does-what): the agents that write, the agents that review, and the people who decide.
4. [Your first day](first-day.md#your-first-day): four commands to run, and how to read a check that fails.

Three more subjects are drawn in [`docs/guide/workflow.md`](workflow.md): the life of one task, the lanes, and how a line of code is traced back to the reason it exists.

Keep in mind that some of what the diagrams show has only been run with stand-ins, or once: pull requests on a live GitHub repository have been read only since 2026-11-27, on the reference repository, where one person holds every role, and no coding-agent runtime has loaded the agent files. Each section says where that applies. [`docs/limits.md`](../limits.md) has the full list.

### Words used here

| Word | What it means here |
|---|---|
| Spec | The written description of one change: what must be true when it is done. It is the file `specs/<spec>/spec.md`. Each requirement in it has an id such as `FR-001`. Each acceptance criterion, a way to test one requirement, has an id such as `AC-001`. |
| Constitution | The project's standing principles, with ids such as `P-1`. A spec names the principles it is held to. |
| Gate | A point where work stops until named people approve. There are eight, G0 to G7. |
| Role | A job at a gate, such as Product Owner or QA. The file `roles.yml` says which person holds which role. |
| Profile | How much of the kit a project uses: Lite, Standard or Regulated. It is set once, in `kit.yml`. |
| Tier | How risky a change is: low, medium, high or critical. |
| Check | A rule the kit can test with a command. Each check has an id that starts with `CK-`, and prints `ok`, `FAIL` or `NOT RUN`. |
| Pipeline | The automation that runs on every push and every pull request. The kit's checks run there too. |
| Evidence | The files the approvers of a gate look at: the spec, the plan, test results and so on. |
| Evidence hash | One fingerprint (a SHA-256 value) of all the evidence files of one gate. Change any file and the fingerprint changes. |
| Decision record | A small file that mirrors one decision at a gate: the commit, the evidence hash, and who approved or rejected, in which role. |
| Brief | One page written for the people at a gate: what changed, the impact, the risks. |
| Work item | One task of the task list, kept as a file with a state such as ready or in review. |
| Lane | The route a change takes through the gates: standard, fast or emergency. |
| Waiver | A recorded exception to a rule, with an owner and an expiry date. |
| Skill | A folder of instructions that a coding agent loads when a task calls for it. This repository has three, and the kit's commands reach a project as skills too. |
| Agent | An AI model that works under a written agent spec. The spec says what the agent may read, what it may write, and what it must never do. |

Commands are written here as `agentic.py <command>`. In this repository that means `python extensions/agentic/scripts/agentic.py <command>`.

## How one change moves

A change starts as a request and ends as a release. In between, agents do the work in stages. After each stage the work stops at a gate and waits for the people named for that gate.

```mermaid
flowchart TD
    subgraph RULES["Once per project"]
        direction LR
        C0(["Team principles"]) -- "constitution" --> G0["G0<br/>Product Owner,<br/>Solutions Architect,<br/>Security and Compliance"]
    end
    subgraph WHAT["What to build"]
        direction LR
        REQ(["Request"]) -- "spec" --> G1["G1 (Lite too)<br/>Product Owner"]
        G1 -- "clarify" --> G2["G2<br/>Product Owner,<br/>Solutions Architect"]
    end
    subgraph HOW["How to build it"]
        direction LR
        H0(["Approved spec"]) -- "plan" --> G3["G3 (Lite too)<br/>Solutions Architect<br/>+ roles from impact"]
        G3 -- "tasks" --> G4["G4<br/>Engineering Manager,<br/>QA"]
    end
    subgraph BUILD["Build and release"]
        direction LR
        B0(["Approved tasks"]) -- "implement" --> G5["G5 (Lite too)<br/>QA<br/>+ roles from impact"]
        G5 -- "verify" --> G6["G6<br/>QA"]
        G6 -- "release" --> G7["G7<br/>DevOps / SRE,<br/>Product Owner"]
    end
    RULES -.-> WHAT
    WHAT --> HOW
    HOW --> BUILD
```

How to read it:

- Each row runs from left to right. A rounded box is where the row starts.
- A word on an arrow is a stage: work that agents do. The kit's names for the stages are spec, clarify, plan, tasks, implement, verify and release.
- A box with square corners is a gate, with the roles that approve it.
- `(Lite too)` marks the three gates that the Lite profile keeps.
- `+ roles from impact` stands for the roles that impact analysis adds. They are explained under the table.
- The top row is not part of a change. G0 approves the constitution, once per project and again when it is amended. The dotted arrow says that every spec names the principles it is held to.

| Gate | Comes after | What the approvers look at | Who approves, by default | Needed in Lite |
|---|---|---|---|---|
| G0 | The constitution is written or amended | The constitution, and the map that says how each principle is enforced | Product Owner, Solutions Architect, Security and Compliance | See below |
| G1 | spec | `spec.md` | Product Owner | Yes |
| G2 | clarify | `spec.md` again, with the answers to its open questions | Product Owner, Solutions Architect | No |
| G3 | plan | `plan.md` and `impact.md`, and what a change of its kind adds, such as a data-change plan or a threat model | Solutions Architect, and the roles impact analysis adds | Yes |
| G4 | tasks | `tasks.md` and `trace-manifest.json` | Engineering Manager, QA | No |
| G5 | implement | The files under `evidence/`, test results among them, and `trace-manifest.json` | QA, and the roles impact analysis adds | Yes |
| G6 | verify | The files under `verification/`: what the independent verifier found | QA | No |
| G7 | release | The files under `release/`, such as the release notes | DevOps / SRE, Product Owner | No |

All these files are in the spec's folder, `specs/<spec>/`. Every gate's evidence also holds its brief (`briefs/<gate>.md`) and anything a reviewing agent wrote for that gate (`reviews/<gate>-*`).

**The roles that impact analysis adds.** At Standard and Regulated a project has a system map: a file that lists the project's components, who owns each one, and what depends on what. A spec says which components it touches. From that, the kit works out who else must approve: the owner of each touched component, the Data Owner for a data store, Platform for a shared component, and Security and Compliance where protected data is involved. Nobody picks these roles. `agentic.py impact` computes them and `agentic.py gate` prints them. [`docs/guide/roles.md`](roles.md) has the exact rules.

**The three profiles.**

- **Lite** needs G1, G3 and G5. One approval, by any one of the listed roles, passes a gate. The line with the evidence hash is optional. Lite has no system map, so impact analysis adds no roles.
- **Standard** needs G1 to G7, and every listed role must approve. One person may hold several roles. One review by that person then counts for each of them.
- **Regulated** needs the same gates as Standard. It adds a domain pack, which is a set of extra rules for a regulated field (the kit ships one for HIPAA). Every spec must have the sections the pack asks for, and the approvers at G7 must have an evidence pack in front of them.

**G0 is recorded, not required.** This is so in every profile. No check asks that a G0 decision exists. Once one exists, the kit holds the constitution to it. A later change to the constitution then fails the check `CK-AMENDMENT` (Standard and Regulated) until its version is raised, an amendment report lists the approved specs it affects, and G0 is approved again.

**What runs this flow.** The kit ships it as three Spec Kit workflows: `agentic-sdd` (one agent), `agentic-sdd-team` (the agent team) and `agentic-sdd-sequential` (one agent that plays each role in turn). Each pauses at every gate the profile needs, in a step called `agentic-gate`. That step takes no input that says "approved". It asks the kit whether a valid approval exists, and waits until one does. After G7, people release. No agent deploys, publishes or tags a release, and the kit has no command that does.

Not yet run: the phase reports record no run of any of these workflows from end to end. The gate step alone was run through Spec Kit's workflow engine, in a test workflow with one gate (Phase 3a report). One model has worked one real change through the sequential mode. That is the [worked example](#a-worked-example) below.

## What happens on a pull request

A gate is passed in one place only: a review on a pull request, written by a named person. Everything else prepares that review or records it.

```mermaid
sequenceDiagram
    autonumber
    participant A as Author<br/>(agent or person)
    participant PR as Pull request
    participant CI as Checks<br/>(pipeline)
    actor R as Reviewer

    Note over A,CI: Run on a live GitHub repository since 2026-11-27,<br/>with one person in every role there.
    A->>PR: push work that is ready<br/>for a gate, with its brief
    PR->>CI: run the checks
    CI-->>PR: ok, FAIL or NOT RUN<br/>for each check
    R->>PR: read the brief, then approve with the line<br/>gate G3 approve sha256:...
    A->>PR: mirror the review into<br/>a decision record
    PR->>CI: run the checks again
    CI-->>PR: do the record, the review<br/>and the evidence agree?
    Note over A,R: Later, a file in the evidence changes. The hash no longer matches.<br/>The kit shows the gate as open again.
```

Step by step:

1. **The checks run.** `agentic.py init` puts a pipeline file into the project: `.github/workflows/agentic-checks.yml`. It runs `selftest` and then `check` when a pull request is opened or updated, when a review is submitted, and on every push to `main`. On a pull request the checks read `roles.yml` and `kit.yml` from the base branch, the branch the pull request will merge into. So a pull request cannot give itself new approvers.
2. **Someone asks for the decision.** `agentic.py brief --spec <spec> --gate G3 --write` writes the brief. `agentic.py gate --spec <spec> --gate G3` lists the evidence files and the roles that must approve, and prints one line, for example `gate G3 approve sha256:…`. The long value at the end is the evidence hash. It also lists any evidence file that is not committed yet.
3. **A person decides.** The reviewer reads the brief, then as much of the evidence as they need, and submits an approving review that contains that line, on a line of its own. To send the work back, they request changes and write `reject` in place of `approve`. A third decision, `approve-with-conditions`, needs at least one condition in the record.
4. **The review is mirrored.** `agentic.py record` copies the review into a decision record under `.specify/agentic/decisions/`. With `--change pull/<n>` it finds the review itself: the one that carries the gate's line for the evidence as it stands. Where the connect extension is installed, a pipeline can do the same with `agentic.py connect mirror`. The record is only a mirror. Writing one approves nothing.
5. **The checks compare.** Three checks read the review itself and compare it with the record: `CK-APPROVER`, `CK-GATE-MIRROR` and `CK-GATE-RECORD`. They fail when the reviewer is not listed in `roles.yml`, or does not hold a role the gate needs. They fail when the review comes from the agent's own account, from the pipeline's account, or from an account that is not a person's. And they fail when the reviewer wrote the change, reviewed another commit, or stated another hash.
6. **A later change re-opens the gate.** If a file in the evidence changes after the approval, the recorded hash no longer matches. `gate` then prints `approve recorded for DIFFERENT evidence (the files changed since)`, and `agentic.py report gates` shows the gate as `open` again. That view compares every evidence file, so it also reacts to routine progress, such as a task ticked off in `tasks.md`. The check that fails is narrower. `CK-AMENDMENT` (Standard and Regulated) compares what was approved in the spec, the plan and the task list, and leaves out progress marks and generated files. It names the gates that need a new decision, and only those: a changed requirement re-opens G1 and G2, a changed plan G3, a new task G4.

What never counts as a decision: a reply in chat, a comment on a work item, an email, a statement by an agent, or an approval of evidence that has since changed.

What is enforced, and what is not:

- A failing check stops a merge only when an administrator has protected the default branch and made `agentic-checks` a required status check. `agentic.py doctor` reports what is missing, and [`docs/admin-setup.md`](../admin-setup.md) lists the settings. Without them the approver rules are convention.
- The kit does not stop anyone pushing to the default branch. It fails the checks afterwards.
- A person may not approve a change they wrote. A project with too few people can allow it in `kit.yml`. The decision record must then say so.
- This path first ran on a live GitHub repository on 2026-11-27, on the reference repository: its owner, who holds every role there, approved two gates of a spec with the single-approver exception, and the pipeline passed the records ([`docs/design/first-gate-on-github.md`](../design/first-gate-on-github.md)). A gate approved by a reviewer who did not also write the change has not been seen. The kit's tests use recorded GitHub responses and the file adapter, a file that stands in for GitHub in tests and proves nothing about who approved.
- Reviews in Azure Repos and in GitLab merge requests are not read.

## Who does what

Three kinds of actor take part in a change: agents that write, agents that review, and people. A reviewing agent did not write what it reviews, and it starts from a new session. Only people approve.

```mermaid
sequenceDiagram
    autonumber
    actor P as People
    participant O as Orchestrator<br/>(agent)
    participant W as Writing<br/>agents
    participant V as Reviewing<br/>agents
    participant R as Repository and<br/>pull request

    Note over O,V: No agent approves a gate, merges,<br/>or pushes to the default branch
    P->>O: start the workflow<br/>with a request
    loop each stage: spec, clarify, plan, tasks, implement, verify, release
        O->>W: dispatch the<br/>stage's authors
        W->>R: write, only inside their own paths
        O->>V: dispatch reviewers, each in a new session
        V->>R: findings: accept, or<br/>say what must change
        opt implement stage, a task is returned
            V-->>W: return it<br/>with a finding
            W->>R: fix it and hand off again
        end
        O->>R: run the checks, write the one-page brief
        O-->>P: stop at the gate<br/>and wait
        P->>R: approve or reject, in a pull-request review
    end
    Note over P,R: So far one model has played every role in turn, for one change.<br/>No agent runtime has loaded these agents yet.
```

The loop runs once for each stage. This table says which agents take part in which stage. An agent that the project's profile does not install is skipped.

| Stage | Agents that write | Agents that review | Gate |
|---|---|---|---|
| spec | Spec Author | Independent Verifier | G1 |
| clarify | Spec Author | none | G2 |
| plan | Architect, Impact Analyst. Also the Data Agent and the Contract Agent, when the impact report says the change needs them | Security and Compliance Reviewer, Independent Verifier | G3 |
| tasks | Architect | Independent Verifier | G4 |
| implement | Test Agent first. Then the owners of the tasks: the Backend, Frontend and AI Implementers, the Data Agent, the Contract Agent | Security and Compliance Reviewer, Independent Verifier | G5 |
| verify | none | Independent Verifier, Drift Sentinel | G6 |
| release | Release Agent | none | G7 |

Three agents are not tied to one stage. The Orchestrator dispatches the others, tracks the work and stops at every gate. Its spec gives it no way to edit a file. The Scribe's spec charges it with each gate's evidence and brief, and with the audit log. The Cartographer drafts the system map from the code.

- **Agents that write** each have a list of paths they may write. An implementer may write only the files its task names, and its own evidence notes.
- **Agents that review** are two: the Independent Verifier and the Security and Compliance Reviewer. Their specs give them no edit tool, so they cannot fix what they review. They accept it, or they return it and say what must change. A task can be returned twice. The third return goes to a person. The Drift Sentinel, listed beside them at the verify stage, only reports where code, specs, the system map and contracts have drifted apart.
- **People** are listed in `roles.yml` with their roles. Each agent supports one role, and the person in that role answers for what the agent produces. `agentic.py team list` prints the pairs. [`docs/guide/roles.md`](roles.md) says what each role looks at.

**An agent never approves, merges, or pushes to the default branch.** The kit holds agents to that in five places:

1. Every agent file the kit renders ends its "never" list with rules that no agent spec can remove. The first is that the agent does not approve, merge, publish or deploy.
2. `agentic.py doctor` runs `CK-CRED` on the credential the kit runs with. It fails when that credential has admin or maintain permission, or can push while the default branch does not require pull-request reviews.
3. `CK-APPROVER` rejects a review made by the agent's own account, by the pipeline's account, or by any account that is not a person's.
4. `agentic.py work integrate` merges a finished task into the spec's feature branch. It stops when the checkout is on the default branch.
5. `CK-AGENT-MEMORY` (Standard and Regulated) fails an instruction file such as `AGENTS.md` or `CLAUDE.md` that tells agents they may push to the default branch, approve or merge. It works from a list of patterns, so it misses the same thing said another way.

What actually stops a push to the default branch is branch protection in GitHub, which an administrator sets. The kit checks the setup and fails afterwards. It does not block the push. Places 2 and 3 read GitHub, and have been tested on recorded responses only.

What the kit cannot see:

- A new session is a procedure, not a proof. The verifier lists the files it read, and `CK-VERIFY-INPUTS` checks that list. Nothing technical stops a runtime from showing a model more.
- Which agent did a piece of work, which model ran and what it cost are recorded as reported. The kit cannot prove them.
- A write outside an agent's paths is blocked before it happens only where the runtime has an event before each tool call, and only for file-writing tools. Everywhere else it is caught at hand-off and in the pipeline, after it was made.
- No coding-agent runtime (Claude Code, GitHub Copilot) has loaded the rendered agent files yet.

### A worked example

Phase 7 took one change of the reference system through the kit. The change makes audit records name the authenticated user (finding C4). Six tasks were created from the task list. The Backend Implementer and the Test Agent wrote the code and the tests. The two reviewing agents, each in a new session, returned three of the tasks once. After one rework round they accepted them. Later the owner ran the solution's own tests, and the verifier went through the record of that run and through the change again: it returned the record once, then accepted it.

- The story, with the run log step by step: [`docs/phase-reports/phase-7-c4-walkthrough.md`](../phase-reports/phase-7-c4-walkthrough.md), sections 2 and 3.
- The files it produced: `examples/healthq/project/specs/004-audit-identity/` (spec, plan, tasks, evidence, briefs, the two reviews) and `examples/healthq/project/.specify/agentic/work/004-audit-identity/` (one file per task, with its history).
- What that run does and does not show: [`docs/phase-reports/phase-10-final.md`](../phase-reports/phase-10-final.md).

No gate is passed for that change. No review carried a gate's line, so its project has no decision record. One model played every agent.

## What you do, by role

A role is a job at a gate. `roles.yml` says which person holds which role, and one person may hold several. The table gives the defaults. A project can change the approvers in `kit.yml`.

| If you are | With the kit you | Start with |
|---|---|---|
| An engineer who builds: backend, frontend or AI | Work one task at a time, inside the files the task names. Run `check` before you ask for a review, and name each test after the criterion it proves. At Standard and Regulated you also approve: at G3 when a change touches a component you own or one a step away from it, and at G5 when it touches yours | [Your first day](first-day.md#your-first-day), and [the life of one task](workflow.md#1-the-life-of-one-task) |
| QA | Approve G4 with the Engineering Manager, then G5 and G6. You look at whether every criterion is traced to a passing test, and at what the independent verifier found | `agentic.py report trace --spec <spec>` |
| Solutions Architect | Approve G2 with the Product Owner, then G3. You look at whether the plan fits the system: what it touches, what it reaches, and its data and contract changes | `agentic.py impact --spec <spec>` |
| Product Owner | Approve G1, G2 and G7. You look at whether this is the right thing to build, and you decide each duplicate candidate | `agentic.py report gates` |
| Engineering Manager | Approve G4. You look at whether the work is cut into tasks with owners, paths and an order that can run | `agentic.py report gates` |
| DevOps / SRE | Approve G7 with the Product Owner. You look at readiness to run the change: rollout, rollback and alerts | `agentic.py report gates` |
| Security and Compliance | Approve G0, the constitution. You join G3 when a change touches something that holds protected data or comes within one step of it, and G5 when it touches it. You approve a waiver marked critical | `agentic.py report waivers` |
| Data Owner or Platform | Join G3 when a change touches a data store or a shared component, or comes within one step of one, and G5 when it touches one | `agentic.py impact --spec <spec>` |
| The repository's administrator | Protect the default branch and make `agentic-checks` a required status check. Without that the approver rules are convention | [`docs/admin-setup.md`](../admin-setup.md) |

A Lite project has G1, G3 and G5 only, and one approval by any listed role passes a gate. [`docs/guide/roles.md`](roles.md) has the exact rules, and what each role looks at.

## One change, seen whole

Added on 2026-11-26, in Phase 12. The kit keeps everything about one change in the repository, in seven places. These commands put it together, and keep three things that were not kept before: the choices made inside a change, the conversation behind it, and its pull requests. None of them approves anything, and none changes how a gate is judged.

| You want | Command | What it will not do |
|---|---|---|
| One page for a change: where it came from, its gates and who approved, the versions of its spec, plan and tasks, its tasks, its branches and pull requests, and what is open | `agentic.py changeset --spec <spec>`. `--json` is for a tool, and `--write` keeps the page as `specs/<spec>/changeset.md` | Decide or judge. It shows what is recorded; the checks judge. A kept page is never gate evidence |
| One line for each change | `agentic.py report changesets` | |
| A record of the choices made inside a change: the question, who asked it, what a person decided and why | `agentic.py decision add --spec <spec> --title "<the question>"`, then `agentic.py decision decide --spec <spec> --id D-001 --outcome "<what was decided>" --owner <person>`. `agentic.py decision list --spec <spec>` shows the log | Know who typed a decision. The log is part of the evidence of G5 instead: the person who approves the implementation approves its decisions, and an entry added later opens G5 again. Since 2026-11-28 a decision can be bound to the review in which its owner approved it: `decision line`, `decision bind`, and `CK-DECISION-REVIEW` |
| What was said before the spec was written | `agentic.py product conversation --spec <spec> --summary "<a few lines>" --link <url> --captured-by <who> --write`. A person who was there confirms it with `--confirmed-by`. For an item of Jira, Azure DevOps or GitHub, `agentic.py connect fetch` keeps a count and a hash of its comments, so a discussion that moves on is noticed | Copy a thread, read a chat system, or say whether a summary is true |
| What is already in the code, before a spec is written against it | `agentic.py search "<text>" --spec <spec>`. Each hit names the node of the system map that owns its file, and what the spec touches comes first | Find meaning. It finds words, in the files git tracks |
| A coding agent that asks the kit directly | The optional extension [`extensions/agentic-mcp`](../../extensions/agentic-mcp/README.md): a read-only MCP server over stdio | Write, approve, or listen on a network |
| Where the children of a programme stand | `agentic.py changeset --spec <parent>`: the parent's page has a section for them, also for a child in another repository. The brief of each of the parent's gates names them, and leaves where they stand to the page | Hold a parent's gate until its children have passed theirs |
| A pull request that you may approve, where you are the only person | `agentic.py init --profile <profile> --open-pr-workflow` adds a workflow that opens the pull request as the workflow's own account | Approve. Read the header of that file before you use it: the repository setting it needs also lets a workflow approve |

Each has a spec under [`docs/design/`](../design/): `changeset.md`, `decision-log.md`, `conversation.md`, `search.md`, `mcp-server.md`, `programme-view.md` and `pull-request-by-workflow.md`. As of 2026-11-26 none of this has read GitHub or a tracker, and no MCP client but the official test client has spoken to the server. [`docs/limits.md`](../limits.md) has the rest of what it has not done.

## What the kit refuses, and where it stops

Some things are refused on the spot by a command. Others are found later by a check, when `check` runs on your machine or in the pipeline.

| If you, or an agent, try to | What happens |
|---|---|
| Hand off a task after changing a file outside the task's paths | `work handoff` stops: the task "changed files outside its declared paths" |
| Start a task while another task in progress could edit the same file | `work claim` stops |
| Review a task you wrote | `work review` stops |
| Review a task without saying who you are, or under a name the project does not know | `work review` stops |
| Return the same task a third time | The task is blocked, and an escalation with both positions is written for a person |
| Approve a gate as an agent, a bot or the pipeline's account | `CK-APPROVER` fails |
| Write a decision record with no review behind it | `CK-APPROVER` fails: the review "was not found" |
| Change an approved spec, plan or task list | `CK-AMENDMENT` fails until the gate is decided again (Standard and Regulated) |
| Start on a spec's tasks before G4 is approved | `CK-GATE-RECORD` fails, on any branch |
| Merge a spec's work into the default branch before G5 and G6 are approved | `CK-GATE-RECORD` fails on the default branch. That is after the merge: the check does not hold the merge back |
| Skip a test, or switch off a lint rule, with no waiver | `CK-WAIVER` fails, for the patterns the kit knows |
| Leave an acceptance criterion with no passing test and no open task | `CK-TRACE` fails: the criterion is a "gap" |
| Put a spec on the fast lane yourself | `CK-LANE` fails (Standard and Regulated) |
| Edit or delete an entry of the audit log | `CK-AUDIT-CHAIN` fails |
| Give the generated page of a change to a gate as evidence | `gate` and `record` stop |
| Record a decision in a change's log under a name that `roles.yml` does not list as a person | `decision decide` stops, and `CK-DECISION-LOG` fails a log edited by hand |
| Name, for a decision, a review that its owner did not approve, or one for an outcome since changed | `CK-DECISION-REVIEW` fails |
| Leave a question of the decision log open, or add one, after G5 was approved | `CK-DECISION-LOG` fails, and G5 is open again |
| Approve a programme's release while one of its children has not passed its own gates | `CK-PROGRAMME-RELEASE` fails (Standard and Regulated) |
| Let a discussion move on after work began, with nobody saying what that means | `CK-CONVERSATION` fails until a Product Owner acknowledges it (Standard and Regulated) |

The kit also has limits you should know before you trust it. Some are named in the sections above. These are four more. [`docs/limits.md`](../limits.md) has them all.

- It does not run your tools. It asks for the record that a test run, a scanner or a migration ran. A record written by hand for a run that never happened is a lie the kit cannot detect.
- It matches words, not meaning. The duplicate check and the requirement lint read text. They miss the same thing said another way.
- It records. It does not certify. The evidence pack supports an audit and certifies nothing. The HIPAA pack is an engineering aid, not legal advice.
- Work that reaches the default branch without G5 and G6 is reported after the merge, not held back. The check also sees such work only by its marks: a ticked task, a finished work item, or a commit that names one.

## More diagrams

[`docs/guide/workflow.md`](workflow.md) goes one level deeper, on three subjects:

- [The life of one task](workflow.md#1-the-life-of-one-task): ready, in progress, in review, done, and what happens when a reviewer returns it.
- [The lanes](workflow.md#2-the-lanes): how a change ends up on the standard, the fast or the emergency lane, and what each asks for.
- [From a line of code back to the reason](workflow.md#3-from-a-line-of-code-back-to-the-reason): requirement, acceptance criterion, task, commit, test, evidence and decision, and the command `agentic.py why <file>:<line>`.

Every diagram on this page and in the guide was checked against the code and the documents. The files are listed at the end of the guide, under [What each diagram was checked against](workflow.md#what-each-diagram-was-checked-against). If you change one of those files, check the diagram too.
