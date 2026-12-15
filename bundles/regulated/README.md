# agentic-regulated: the Regulated profile as a Spec Kit bundle

**Who it is for.** A team in a regulated field that has to show its evidence at a release. Regulated is Standard with a domain pack: every spec has the sections the pack asks for, and the approvers of a release have an evidence pack in front of them. The kit ships one pack, for HIPAA, and this bundle brings it.

This bundle is the Regulated profile of agentic-spec-kit with the HIPAA pack, twelve parts:

- the extensions `agentic`, `agentic-hipaa`, `agentic-system`, `agentic-quality`, `agentic-product`, `agentic-connect` and `agentic-team`
- the preset `agentic-regulated`
- the step `agentic-gate`
- the workflows `agentic-sdd`, `agentic-sdd-team` and `agentic-sdd-sequential`

It is what the kit's install script installs for the profile, file for file, with one difference that is Spec Kit's: on Windows it writes a workflow that it gets from a catalog for the first time with Windows line ends, so there the three workflow files have the kit's lines and not the line ends the script leaves. Every part is pinned at the kit's one version.

## Install by name

From the root of a project set up with `specify init`. The first five lines add the kit's catalogs to the project, once; the sixth installs the bundle. They are the lines of [the install guide](https://github.com/imatiqul/agentic-spec-kit/blob/main/docs/install.md), "Install by name", which also says what adding a catalog changes for a project, and what to do when a line stops at GitHub's limit on requests. The lines are the same in bash and in PowerShell.

```bash
specify extension catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/extensions.json --name agentic-spec-kit --install-allowed
specify preset catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/presets.json --name agentic-spec-kit --install-allowed
specify workflow catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/workflows.json --name agentic-spec-kit
specify workflow step catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/steps.json --name agentic-spec-kit
specify bundle catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/bundles.json --id agentic-spec-kit
specify bundle install agentic-regulated
```

Then wire the path guard. The agent team's guard runs before each tool call of a coding agent and blocks a file write outside the work in progress. A bundle's install leaves out the hook that runs it; turned off and on again, the extension gets its hook:

```bash
specify extension disable agentic-team
specify extension enable agentic-team
```

Spec Kit finds a bundle's parts through catalogs only, and a release of the kit carries them. The [releases page](https://github.com/imatiqul/agentic-spec-kit/releases) lists the published ones.

## First steps

```bash
python .specify/extensions/agentic/scripts/agentic.py init --profile regulated --repository owner/name
python .specify/extensions/agentic/scripts/agentic.py doctor
```

`init` writes the project's first files. `doctor` says what is still to set up, the people in `roles.yml` among it, and whether the path guard is on, on this machine. In your coding agent, start with `/speckit.agentic.guide`: it says where a change stands and which command to run next. The install guide goes on from its section 2.

## With the script, from a clone or an archive of the kit

From the root of a project set up with `specify init`:

```bash
bash path/to/agentic-spec-kit/scripts/install.sh . regulated hipaa
```
```powershell
path\to\agentic-spec-kit\scripts\install.ps1 -Project . -Profile regulated -Pack hipaa
```

Either way, go on with `agentic.py init`, as above.

## Remove

`specify bundle remove agentic-regulated`, after the line that takes the guard's hook out. [The removal guide](https://github.com/imatiqul/agentic-spec-kit/blob/main/docs/remove.md) has the lines and what they leave in the project.

## What is checked

In `tests/test_releases.py`, Spec Kit's own `specify bundle validate --path bundles/regulated --offline` finds the manifest well-formed, `specify bundle build` makes an artifact of this folder, and the list above is held to the two install scripts. `tests/test_release_by_name.py` installs this bundle by its name through Spec Kit, from a stand-in for GitHub's release host, compares every installed file with the kit's, walks a newcomer's first steps in that project, and holds the lines above to the install guide's. The kit's release check installs the bundle from GitHub itself and removes it again. `docs/limits.md` says on which systems each of these has run, and that no coding agent's runtime has run the path guard yet.

The kit's optional extension, the MCP server, is in no bundle and in no install script. A person adds it; its own README, under `extensions/`, says how.
