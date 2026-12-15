# Move a project to a newer kit

The kit's code is copied into a project, under `.specify/`. A newer kit reaches the project when the install script of that newer kit is run there again. This page says how, what to look at afterwards, and what has and has not been tried (`docs/design/releases.md`, REL-5). To take the kit out of a project instead, see `docs/remove.md`.

A project has the kit in one of two ways (`docs/install.md`). Through the install script, from a clone or an archive of a commit: then an update goes from one commit of the kit to another, the steps below are for it, and the project has to write down which commit it has, because no file that the install copies says so. Or by name, from a published release: then an update is one command, in "From a release, by name" below. Until 2026-12-13 no release was published, so the first way is the one that had been used; release 0.7.0 is published since that day (`docs/limits.md`). Since 2026-12-07 every part carries the kit's one version and `agentic.py --version` prints it; two commits between two releases carry the same version.

## The steps

Run them on a branch, from the root of the project.

**1. Read what changed.** In the newer kit, `docs/release-notes.md` from the entry after the commit you have. Look for a check that is new or stricter, a setting that is new in `kit.yml`, and anything the notes say is changed by hand.

**2. Keep what the checks say now.**
```bash
git switch -c kit-update
python .specify/extensions/agentic/scripts/agentic.py check --base-ref origin/main > ../checks-before.txt
```

**3. Get the newer kit.** A clone at the commit you want, or its archive with no clone (`docs/install.md`, "Install without a clone").

**4. Run the newer kit's install script, with the profile the project has.**
```bash
bash path/to/newer/agentic-spec-kit/scripts/install.sh . standard     # or lite, or: regulated hipaa
```
```powershell
path\to\newer\agentic-spec-kit\scripts\install.ps1 -Project . -Profile standard      # add -Pack hipaa for regulated
```
The script installs every part over what is there. The profile's preset is the one part Spec Kit refuses to add twice, so the script updates it in place with `specify preset update`. A script from before 2026-12-07 stops at the preset with "already installed": run the newer kit's script, not the one the project was installed with.

Where the project has the MCP server, add it again as well; no profile installs it:
```bash
specify extension add --dev path/to/newer/agentic-spec-kit/extensions/agentic-mcp --force
```

**5. Look at what the install does not touch.** These were written once, and they are the project's own from then on.

| What | Where | What to do |
|---|---|---|
| The workflows that `init` copied | `.github/workflows/agentic-checks.yml`, and `agentic-open-pull-request.yml` where the project has it | Compare each with its template, `.specify/extensions/agentic/ci/<name>`. Where the copy is the template, take the new template whole. Where the project changed its copy, keep those differences and take the rest by hand |
| The connect workflow, copied by hand | wherever the project put it, for example `.github/workflows/agentic-connect.yml` | Compare with `.specify/extensions/agentic-connect/ci/github-actions.yml`, or the template of your pipeline |
| The settings | `.specify/agentic/kit.yml`, `roles.yml`, `constitution.map.yml` | Nothing, unless the release notes name a new setting. Do not run `init --force`: it writes all three again from the templates, and the people in `roles.yml` are gone |
| The agent definitions | `.specify/agentic/agents/*.yml` | `team init` keeps every definition the project has. A change to a shipped definition is taken by hand; the release notes say when there is one |
| The rendered agent files | `.claude/agents/`, `.github/agents/`, `.specify/agentic/agents/rendered/` | Run `agentic.py team render`. `CK-AGENT-SPEC` fails where a file differs from a fresh render |
| A domain pack's copy | `.specify/agentic/packs/<pack>.yml` | Compare with `.specify/extensions/agentic-<pack>/pack.yml`. `agentic.py init --profile <profile> --pack <pack>`, without `--force`, copies it again and leaves the settings alone |
| The Spec Kit release the project is pinned to | `upstream.speckit` in `kit.yml` | Nothing: an update of the kit does not move it. Upgrading Spec Kit itself is another change (`docs/install.md`, "Which Spec Kit") |

A template that changed is named in the release notes. The latest is `agentic-checks.yml`, on 2026-12-07: its step for a push now gives the drift check the list of changed files, and gives no base on the first push of a branch (`docs/design/drift-in-pipelines.md`). The Azure Pipelines and GitLab CI files of the connect extension changed with it.

**6. Check, and compare with before.**
```bash
python .specify/extensions/agentic/scripts/agentic.py selftest
python .specify/extensions/agentic/scripts/agentic.py check --base-ref origin/main > ../checks-after.txt
diff ../checks-before.txt ../checks-after.txt
```
A check that is new shows up as a new line. A check that now fails where it passed is either a stricter rule that the project has to meet, or a fault of the newer kit: the release notes say which rules changed. Where a spec or a plan is changed to meet a stricter rule, its reviewer's page is stale; build it again with `agentic.py brief --spec <id> --gate <gate> --write`.

**7. Write down which kit the project has.** The commit of the kit and the date, in a file of the project. The reference repository keeps them in `.specify/agentic/README.md`.

**8. Commit the update on its own and open a pull request.** One commit with the kit's code alone is easy to compare with the kit: each folder under `.specify/extensions/` then has the same git tree id as its folder in the kit at that commit. Workflows and notes go in a second commit. Before you commit, leave out what belongs to the machine: `docs/install.md`, "Before you commit `.specify/`".

## From a release, by name

For a project that installed a bundle by its name (`docs/install.md`, "Install by name"). This stands in for steps 3 and 4 above; steps 1, 2 and 5 to 8 stay as they are.

```bash
specify bundle update agentic-standard     # the bundle the project installed
specify extension update agentic-mcp       # where the project has the MCP server: no bundle brings it. Spec Kit asks before it updates
python .specify/extensions/agentic/scripts/agentic.py --version
```

A bundle's update leaves the agent's events as they were. Where the two lines of the install guide had wired the path guard, it stays wired, and the hook starts the newer guard. Where they never ran, they are still needed: `specify extension disable agentic-team`, then `specify extension enable agentic-team` (`docs/install.md`, "Install by name"). Tried on 2026-12-14 on Linux against a stand-in for GitHub, with Spec Kit 1.5.0 and 1.4.3, from one release to a newer one; a test does the same. A release that changed which events an extension asks for would need the two lines once more, and none has.

**From release 0.7.0 to 0.7.1.** The update brings the newer guard: it reads an agent's name as GitHub Copilot gives it, it blocks Copilot's write where the guard itself fails, and where the hook's Python has no PyYAML it hands over to the project's own `.venv`. It brings `doctor`'s lines on the path guard, and the note for Copilot that `CK-AGENT-SPEC` and `team list` print. The newer guard also reads the call that a runtime hands it as UTF-8, with or without a byte order mark in front of it. It leaves the hook as it was, and what the project wrote. After it, `python .specify/extensions/agentic/scripts/agentic.py doctor` says whether the guard is on. When this was written, on 2026-12-14, release 0.7.1 was not published, so no project had been updated from one published release to the next; the kit's tests do it against a stand-in, between two releases built for it.

Spec Kit keeps each catalog it has read for an hour, in the project, and has no option to read one again sooner. So within an hour of a release, or of the project's last look at the catalogs, the update can stop with 1 and say that the bundle is pinned to a version its catalog has no release for: the bundle's own manifest names the new version, and the catalogs the project remembers still name the old one. Wait, or remove the four folders that hold the copies and run the update again:

```bash
rm -r .specify/extensions/.cache .specify/presets/.cache .specify/workflows/.cache .specify/workflows/steps/.cache
```
```powershell
Remove-Item -Recurse .specify\extensions\.cache, .specify\presets\.cache, .specify\workflows\.cache, .specify\workflows\steps\.cache
```

Tried on Linux on 2026-12-07, with Spec Kit 1.4.3 and 1.4.8, against a stand-in for GitHub's release host, from one release of the Lite bundle to the next. Within the hour the update ended with 1, as above. With the four folders removed it ended with 0, and every part was the newer release's, file for file. A test repeats it (`tests/test_release_by_name.py`). `specify bundle update` leaves the MCP server as it is, because no bundle brings it. `specify extension update agentic-mcp` named the newer version and asked "Update these extensions? [y/N]"; with no answer it ended with 1 and changed nothing, and answered with `y` it moved the MCP server to the newer release, file for file. That was done by hand, once with each release of Spec Kit. Not tried: any of this against GitHub, where no release was published that day; on Windows or macOS, the PowerShell line among it; and the Standard and Regulated bundles.

## What an update changes, as seen

**In a project that Spec Kit set up.** Tried once, on 2026-12-07 at 06:14 UTC, on Linux with Spec Kit 1.4.3: a new project with the Standard profile of the kit at `eee22a0` (2026-11-29), with `init` and `team init` run and everything committed, then the install script of the kit as it is with this page.

- The script ended with 0.
- Changed under `.specify/extensions/`: the kit's code, in three of the six extensions, one file of it new.
- Changed by Spec Kit: the dates in `.specify/extensions/.registry` and `.specify/presets/.registry`; the dates and the folder the kit was installed from in `.specify/workflows/workflow-registry.json`; `.specify/workflows/steps/step-registry.json`; and `.specify/extensions.yml`, where the same hooks stand in another order.
- One compiled file of the gate step, under `.specify/workflows/steps/`, which nothing keeps out of git (`docs/install.md`).
- `check` said the same before and after, line for line. The self-test passed on its 109 fixtures before and after. `team render` changed nothing. `agentic-checks.yml` was still its template.

**In the reference repository**, which Spec Kit never set up. It took a newer kit four times in November 2026, and a fifth update was prepared on 2026-12-07. Each time the install script ran with the Regulated profile and the HIPAA pack, and the checks were compared before and after.

- Each folder under `.specify/extensions/` had the same git tree id as its folder in the kit, every time.
- The profile preset, the gate step, the Spec Kit workflows, their registries and the two lock files were left out of the commit each time: without Spec Kit's own setup nothing there can run them. That is also why the reference repository never met the script stopping at the preset.
- The copied workflows were compared with their templates each time. In each of the four updates of November the template of the connect workflow had changed, and in the first the template of `agentic-checks.yml` as well. The connect workflow there differs from its template on purpose, in three places listed at its top, and those were carried over by hand each time. In the fifth update no template had changed.
- Once a shipped agent definition had changed by one line. The project's copy was changed by hand and the runtime files rendered again.
- A stricter check showed up in the comparison where it applied. In the update of 2026-12-07, `CK-ROLLOUT` failed on the rollout files of three specs that it had passed before, until four of their scope lines were put in quotes.

## What was never tried

- **An update on Windows.** `install.ps1` run a second time is tried by `tests/test_releases.py` in the kit's own pipeline, with the Lite profile. Its first run there is the first run of that script's new lines anywhere.
- **A whole change of profile.** What was seen on 2026-12-07, on Linux with Spec Kit 1.4.8: run with another profile, the script adds that profile's preset beside the old one. Both are then installed at the same priority, and Spec Kit breaks the tie by the preset's id, so `agentic-lite` stays in front of `agentic-standard`. `specify preset remove agentic-lite` removed the old one. What else a change of profile needs, in `kit.yml` and in what the wider profile asks for, was not tried.
- **Going back to an older kit.** Run the older kit's script; a script from before 2026-12-07 stops at the preset, as above.
- **An update by name against GitHub.** `specify bundle update` and `specify extension update` were tried against a stand-in for GitHub's release host, with the Lite bundle and the MCP server ("From a release, by name", above). Release 0.7.0 is published since 2026-12-13. It is the one release there is, so no update from one published release to the next has run against GitHub.
