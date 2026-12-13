# Take the kit out of a project

The kit's code is copied into a project, under `.specify/`, and the kit's own commands write a few files beside it. This page says how to take both out again, what stays, and what has and has not been tried (`docs/design/release-by-name.md`, REL-19).

Run the lines on a branch, from the root of the project. They are the same in bash and in PowerShell. Nothing here touches a file the project had before the kit came: the tests of this page hold that.

## 1. The parts Spec Kit installed

How they go depends on how they came (`docs/install.md`).

### After an install by name

One command removes what the bundle brought.

```bash
specify bundle remove agentic-lite              # or agentic-standard, or agentic-regulated
specify extension remove agentic-mcp --force    # the MCP server, where you added it: no bundle brings it
```

### After the install script

Spec Kit has no record of a bundle then: `specify bundle remove` ends with 1 and says that the bundle is not installed. Each part goes by its own command, in this order, the core extension last. `specify extension remove` asks before it acts, and `--force` answers it.

```bash
specify workflow remove agentic-sdd
specify workflow remove agentic-sdd-team
specify workflow remove agentic-sdd-sequential
specify workflow step remove agentic-gate
specify preset remove agentic-lite                  # the preset of your profile: or agentic-standard, or agentic-regulated
specify extension remove agentic-team --force
specify extension remove agentic-connect --force    # Standard and Regulated have this one and the next three
specify extension remove agentic-product --force
specify extension remove agentic-quality --force
specify extension remove agentic-system --force
specify extension remove agentic-hipaa --force      # where the pack was installed
specify extension remove agentic-mcp --force        # where you added it
specify extension remove agentic --force
```

Leave out the lines for parts the project does not have: `specify extension list` shows the extensions that are there. A line for a part that is not installed ends with 1, says so, and changes nothing.

### The catalogs, after an install by name

The five catalogs that the install guide's lines added stay in the project's lists until they are taken out. While a project names a catalog for a kind, Spec Kit reads only that catalog for that kind, so taking the kit's out gives the project Spec Kit's own catalogs back.

```bash
specify extension catalog remove agentic-spec-kit
specify preset catalog remove agentic-spec-kit
specify workflow catalog remove 0               # the number that `specify workflow catalog list` shows before agentic-spec-kit
specify workflow step catalog remove 0          # the number that `specify workflow step catalog list` shows before it
specify bundle catalog remove agentic-spec-kit
```

Spec Kit takes a name for three of the kinds and a number for the other two. The number is 0 where the kit's catalog is the only one the project added.

## 2. What the kit's own commands wrote

Spec Kit removes what it installed and nothing else. What `init` and `team init` wrote is still there afterwards.

| What | Where | What to do with it |
|---|---|---|
| The pipeline's file, from `init` | `.github/workflows/agentic-checks.yml`, or the Azure Pipelines or GitLab CI file you copied | **Delete it with the kit.** It calls the kit's script, which is gone, so every run of it would fail |
| The agents rendered for each runtime, from `team init` | `.claude/agents/<agent>.md` and `.github/agents/<agent>.agent.md`, one for each spec in `.specify/agentic/agents/` | Delete them with the kit: they send an agent to commands that are gone. Other files in those two folders are not the kit's |
| The project's settings and records | `.specify/agentic/`: `kit.yml`, `roles.yml`, the constitution's map, the agents' specs, and what the project recorded there since, the audit log among it | Yours to keep or delete. It is the project's record of who approved what, and git keeps it in its history either way |
| A line for git | `.specify/extensions/.gitignore`, from the install script | Harmless |

Spec Kit keeps lists, caches and locks of its own under `.specify/`. After an install by name, four cache folders still hold the copies it made of the kit's catalogs: `.specify/extensions/.cache`, `.specify/presets/.cache`, `.specify/workflows/.cache` and `.specify/workflows/steps/.cache`. Nothing in them is installed, and they can be deleted. Nothing else of Spec Kit's names the kit once the lines of section 1 have run.

The specs under `specs/` are the project's and stay.

## 3. Outside the repository

- **The branch rule.** Where the kit's check is a required status check, take it out of the rule, or no pull request can merge once the pipeline's file is gone.
- **CODEOWNERS.** The lines you added for `.specify/` can go with it.
- **The MCP client.** Where you set up the MCP server, its entry in `.mcp.json` or in the editor's settings names a script that is gone.

## What was tried

- **On Linux, on 2026-12-13, with Spec Kit 1.5.0 and 1.4.3.** After an install by name from release 0.7.0 on GitHub: each of the three bundles removed with one command; and the Lite bundle with the MCP extension added and `init` and `team init` run, then the five catalogs taken out. After the install script: Lite, Standard and Regulated, part by part. Each time no file of the new project was changed or gone, and what was left is what section 2 names.
- **By the kit's tests.** `tests/test_release_by_name.py` runs the lines of section 1: after an install by name from a stand-in for GitHub's release host, and after each install script the system can run. The kit's pipeline runs those tests on Linux, Windows and macOS. They first ran on Windows and on macOS on 2026-12-13, in the run of pull request 21, and passed; in that run `install.ps1` set up the Regulated profile with the HIPAA pack for the first time. The pipeline's page on GitHub has the runs since.
- **Not tried.** A project that has worked specs through the kit: every trial removed the kit from a project that had just been set up. A project with catalogs of its own beside the kit's. The Azure Pipelines and GitLab CI files.
