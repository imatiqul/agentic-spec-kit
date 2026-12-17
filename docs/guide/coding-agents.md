# Use it with Claude Code or GitHub Copilot

The skills, the commands and the agent team, and what a coding agent has run so far. Until 2026-12-16 this was part of the [README](../../README.md).

The kit reaches a coding agent in three ways. All three are files in a repository, so they are reviewed like any other change.

**1. Three skills in this repository.** They are in [`.claude/skills/`](../../.claude/skills/), written to the open [Agent Skills](https://agentskills.io) format. Claude Code reads that folder. GitHub Copilot reads it too: GitHub's documentation names `.github/skills`, `.claude/skills` and `.agents/skills` as the places for a project's skills (read on 2026-11-23). So there is one copy, and it serves both.

| Skill | What it does | Where it works |
|---|---|---|
| `agentic-spec-kit-try` | A first tour on the sample project: five commands that write nothing, each result explained, then `agentic.py demo`, which shows one gate being decided in a throwaway project | In a clone of this repository |
| `agentic-spec-kit-install` | Installs the kit into a Spec Kit project and configures it, then walks you through what only people do | In a clone of this repository, working on your project |
| `agentic-spec-kit-review` | An independent review of a change, from the diff and the requirement alone: findings with file and line, then accept or return. It never edits | In any repository, with or without the kit |

Ask in plain words, or name the skill with a slash in front, as in `/agentic-spec-kit-try`. To have the review skill in another repository, copy its folder there:

```bash
mkdir -p .claude/skills && cp -R path/to/agentic-spec-kit/.claude/skills/agentic-spec-kit-review .claude/skills/
```

Use `.github/skills` in place of `.claude/skills` where the repository keeps its Copilot skills there.

**2. The kit's commands, in a project that has it.** The install adds them, and Spec Kit puts them where the project's coding agent reads them: `.claude/skills/` for Claude Code, `.github/skills/` for GitHub Copilot. Spec Kit writes a command's name with dots in documents and with hyphens as a skill: `/speckit.agentic.guide` is the skill `speckit-agentic-guide`.

| Command | What it does |
|---|---|
| `/speckit.agentic.guide` | Says where a change stands, what is needed next and from whom, and which command to run. Start here |
| `/speckit.agentic.check` | Runs every check the profile requires and reports failures |
| `/speckit.agentic.gate` | Shows a gate's evidence, its hash, and the line a reviewer pastes |
| `/speckit.agentic.verify` | Runs an independent verification with a declared, limited set of inputs |
| `/speckit.agentic.trace` | Builds the trace manifest and shows which criteria are proven, in debt or a gap |
| `/speckit.agentic.waive` | Drafts a waiver for one suppression, for a person to approve |
| `/speckit.agentic.doctor`, `.init`, `.adopt` | Setup: what is enforced here, the first configuration, and taking on an existing codebase |
| `/speckit.agentic-team.orchestrate`, `.role` | Run one stage with the agent team, or play one of its roles in a single session |

Standard and Regulated add commands for the system map, impact analysis, change plans, quality packs, shaping a spec before its first gate, sealing a release, and connections to trackers and pipelines.

**3. The agent team.** `agentic.py team init --runtimes claude,copilot,sequential` renders the kit's agents for each runtime you name: subagents in `.claude/agents/` for Claude Code, custom agents in `.github/agents/` for GitHub Copilot, and one file for the sequential mode, in which one agent plays each role in turn. Lite installs six agents, Standard and Regulated sixteen. [`docs/adapters/agent-runtime.md`](../adapters/agent-runtime.md) says what each runtime enforces itself, and what it does not.

**Run in a coding agent so far: one skill.** On 2026-11-23 the owner ran `/agentic-spec-kit-try` in Claude Code and in GitHub Copilot, in his clone on Windows. What is on record of those two sessions is in [`docs/limits.md`](../limits.md), under "Never run". Neither tool has run the other two skills, the kit's commands in a project, or the agent files. What was done for those instead: the three skills were checked with the reference validator of the Agent Skills specification, every command they name was run by hand, and on Spec Kit 1.4.3 the install was seen to put the commands in `.claude/skills/` for the `claude` integration and in `.github/skills/` for the `copilot` integration.
