# Charter

## Mission
Create `agentic-spec-kit`: an open-source, MIT-licensed Agentic Specification-Driven
Development toolkit that builds on github/spec-kit. A team of specialised agents
drafts, builds and verifies; named humans review and approve at every gate. Nothing
advances past a gate on an agent's say-so.

The kit treats a change as a change to a system, not to one repo: every spec knows
which data stores, shared components, contracts and other applications it touches,
who owns them, and who must approve.

Prove it on a real system, described in `reference/20-healthq.md`.

## Non-goals
- Not a fork of spec-kit unless the audit proves a core change is unavoidable.
- Not a compliance certification, legal advice, or a substitute for an auditor.
- Not a deployment tool. The kit prepares release evidence; it does not release.
- Not autonomous delivery. No configuration of the kit lets an agent approve.
- Not a rebuild of community extensions that already do the job well.

## Release slices
| Slice | Name | Contains |
|---|---|---|
| 0.1 | Govern | Roles, gates, enforcement, risk tiers, profiles, waivers, traceability, audit log, self-tests |
| 0.2 | System | System map, impact analysis, change packs, supply chain |
| 0.3 | Team | Agent team, coordination, sequential fallback |
| 0.4 | Depth | Change lanes, amendments, quality packs, agent operations, integrations, auditor pack |
| 0.5 | Truth | Intake, requirement quality, living capability specs, duplicate detection, outcomes, lineage |
| 0.6 | Connected | Requirement sources, pipelines, review mirroring, notifications |

Each slice must be usable on its own. Each requirement in `spec/` carries its slice.

## Decisions I have made (change these before running if wrong)
- D1 Repos: toolkit in a new repo `imatiqul/agentic-spec-kit`. The reference example
  lives in `examples/healthq/` inside it and points at the healthcare repo by commit
  SHA; it does not copy source code.
  Amended 2026-11-22: the reference's constitution, system map and specs also go on
  a feature branch of the healthcare repo, for review in a draft pull request.
  `examples/healthq/project/` here stays as the copy the kit's tests check. Still no
  source code is copied.
- D2 Disclosure: the toolkit repo is public. On 2026-11-22 I accepted publishing findings C1–C6 before they are fixed in the healthcare repo.
- D3 People: I am the only human and hold every role. Record approvals under my
  GitHub identity with the role I am acting in. Where separation of duties would
  need a second person, record "single-approver exception"; never imply two people.
- D4 Pushes: feature branches and draft PRs are allowed in both repos. Never push
  to main, merge, mark a PR ready for review, or approve.
  Amended 2026-11-22: when I approve a change, the agent may also carry it out —
  commit and push it, edit this charter for it, and touch the healthcare repo for
  it. The rest stands: the agent never merges, marks a PR ready for review, or approves.
- D5 Agent runtimes: Claude Code subagents first, GitHub Copilot custom agents
  second, and a sequential single-agent mode that every workflow must also support.
- D6 Upstream: built on github/spec-kit `v1.4.3`, commit `980b3d0`, dated
  2026-11-19, and tested through `specify-cli` 1.5.0, dated 2026-12-09. A project
  is pinned to the release that set it up; a newer release passes with a note
  (UPR-1 to UPR-6). Record both releases and their dates in every artifact that
  depends on them.
  Amended 2026-12-07. Until then: pinned to `v1.4.3`, and that tag and date
  recorded in every artifact.
  Amended 2026-12-12: tested through 1.5.0. Until then: through 1.4.8, dated
  2026-12-04.
- D7 Reuse first: learn from community extensions and optionally integrate them;
  build only what is missing. No hard community dependency in slice 0.1. Design
  references: `spec-kit-ado` (approver identities and hash-bound sign-off),
  `spec-gates` (enforcement at agent, git and CI boundaries), `specassay` (durable
  IDs and trace gate). Community extensions are unaudited, so read the source of
  anything proposed as a dependency or optional integration.
- D8 Cross-application proof: the healthcare repo is one repo, so cross-repo and
  shared-component features are proven on a synthetic fixture, `fixtures/multi-app/`
  (two services, one shared library, one shared database, one external API stub).
- D9 Order: slices ship in order. Slice 0.4 is designed early but built only after
  the end-to-end walkthrough passes on 0.1–0.3. If the walkthrough exposes a core
  problem, fix the core first.
- D10 Proportionality: three adoption profiles (Lite, Standard, Regulated). The
  reference example uses Regulated. No later slice may make Lite heavier.
- D11 First adapters: GitHub for enforcement, PostgreSQL plus one non-relational
  store the reference system uses, HIPAA as the first domain pack. An Azure DevOps
  approval design already exists in the community (`spec-kit-ado`) and informs the
  adapter interface.
- D12 Delivery shape: extension + presets + workflow + custom gate step + bundles on
  unmodified upstream. No fork.

## Decision log
| Date | Phase | Decision | Source |
|---|---|---|---|
| 2026-11-21 | 0 | Approved delivery shape (D12), pin v1.4.3 (D6), reuse stance (D7), full source review of the three design references in Phase 2, read-only clone of the healthcare repo at head of `main` | Owner approval in chat ("yes, go ahead"); charter updated by the agent on that approval |
| 2026-11-22 | 3d | Keep the toolkit repo public, including the Phase 1 findings C1–C6. Replaces the earlier D2 | Owner instruction in chat ("Keep it public") |
| 2026-11-22 | 3d, 3e | Approved the 35 decisions the agent made without me while building slices 0.4 to 0.6, listed in the Phase 3d and 3e reports. They include: two new slices, 0.5 Truth and 0.6 Connected; building them before the rest of 0.4, which is not the order in D9; and tracker adapters built without reading the source of the community extensions that overlap them, which D7 asks for | Owner approval in chat ("Needs you: approve"); charter updated by the agent on that approval |
| 2026-11-22 | 4 | Approved the reference constitution for HealthQ Copilot at gate G0, as drafted: 25 principles, 80 percent changed-line coverage, a 600-line file limit | Owner approval in chat ("Needs you: approve") |
| 2026-11-22 | 5 | When I approve a change, the agent may also carry it out: edit this charter, commit and push, and touch the healthcare repo. Amends D4, and W4 and W7 of the working rules | Owner instruction in chat ("For followings so that you can go ahead and edit as well when I approve - editing the charter (your rule W7 says I propose, you edit), committing or pushing, or touching the healthcare repo.") |
| 2026-11-22 | 5 | Approved the first batch of reference specs (C1 to C6, N1, N2) at gates G1 and G2. At G2, fourteen assumptions were accepted and four clinical ones were left as conditions for a clinician to settle at G3. The two pairs of specs the kit listed as similar were recorded as distinct | Owner approval in chat ("G1: yes", "G2: approve") |
| 2026-11-22 | 5 | Move the reference into the healthcare repo: its constitution, system map and specs go on a feature branch there, for review in a draft pull request. Amends D1 | Owner approval in chat ("Move the reference into the healthcare repo? yes") |
| 2026-11-22 | 5 | Merged the reference's first batch into the healthcare repo's `main` myself (pull request #72, `main` at `8d04df3`) | Owner in chat ("merged PR"); the agent checked the remote |
| 2026-11-22 | 5 | Approved the second batch of reference specs (H1 to H6, N3, N4) at gates G1 and G2, with every assumption accepted; the four pairs the kit listed as similar were recorded as distinct. Approved an amendment to the reference constitution, version 2: P-7 no longer says PHI is redacted before it reaches a browser | Owner approval in chat ("Batch 2, waiting on you: go ahead") |
| 2026-11-22 | 5 to 10 | Carry on to the end without stopping at each batch or gate, then re-evaluate, then wait; I push. No gate is passed by this: work drafted ahead of a gate is marked as waiting for it | Owner instruction in chat ("continue to finish everything and reevaluate then wait to push by myself") |
| 2026-12-07 | 13 | After the re-evaluation: D6 reworded as above. Every part of the kit gets one version, and a release gets a tag; the agent took 0.7.0, since no number was named, and the tag is the owner's to push. A release job may have write permission in the kit's own pipeline, in that job only. `install.ps1` stays for Windows | Owner approval in chat ("yes, go ahead"), in answer to the four decisions the agent listed in chat after the Phase 13 report; the reading of that answer is the agent's, and it told the owner so before acting |
| 2026-12-12 | 13 | The newest release the kit is tested with moves from `specify-cli` 1.4.8 to 1.5.0, which upstream published on 2026-12-09: D6 reworded as above, and the kit's own pipeline installs 1.5.0 where it installed 1.4.8 (UPR-6) | Owner instruction in chat ("move to 1.5.0"), in answer to the agent's question after the kit's tests had passed with 1.5.0 on Linux; the agent had said that the move touches D6 |

## Glossary
- **Gate**: a point where work stops until a human records a decision.
- **Role**: a human accountability. **Agent**: a model-driven worker supporting a role.
- **System map**: the versioned record of what exists and what depends on what.
- **Node / edge**: a thing in the map / a dependency between two things.
- **Touches**: nodes a spec changes. **Depends on**: nodes or specs it relies on.
- **Risk tier**: Critical, High, Medium or Low; sets reviewers, test depth, evidence.
- **Profile**: how much of the kit a team adopts (Lite, Standard, Regulated).
- **Lane**: the route one change takes through the gates (standard, fast, emergency).
- **Pack**: a set of rules for one kind of change or one quality dimension.
- **Adapter**: the binding of a neutral rule to one platform or technology.
- **Waiver**: a recorded, owned, expiring exception to a rule.
- **Evidence bundle**: the files a human needs to decide at a gate.
