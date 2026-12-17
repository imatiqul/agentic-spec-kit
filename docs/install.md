# Install

Needs: Spec Kit 1.4.3 or later (`specify --version`; the kit is tested with 1.4.3 and 1.5.0), Python 3.10 or later with PyYAML (3.11 or later if agents use a Codex `.codex/config.toml`), git. For real approvals: a GitHub repository and the `gh` CLI.

## Before you start
A project needs three things first. They are yours to do; the install does none of them.

```bash
uv tool install specify-cli                     # Spec Kit: 1.4.3 or later. Itself it needs Python 3.11 or later
specify init my-project --integration claude    # or copilot; this makes the .specify/ folder
cd my-project && git init -b main               # `specify init` on its own leaves a folder that is not a git repository
```

- **Which Spec Kit.** The kit was built on 1.4.3 and accepts every later release. Its own pipeline installs it through two: 1.4.3, on Windows, and 1.5.0, the newest on PyPI on 2026-12-12, on Linux. Until that day the second was 1.4.8. `init` writes the release your project was set up with into `kit.yml`, as the project's pin, and `doctor` holds the project to it. On a release newer than 1.5.0, `doctor` passes and says in a note that nobody has tried this version of the kit on it. To install one release, name it: `uv tool install specify-cli==1.5.0`. When Spec Kit is upgraded in a project and records the new release in `.specify/init-options.json`, `CK-UPSTREAM-PIN` fails until a person moves `upstream.speckit` in `kit.yml` to that release (`docs/design/upstream-releases.md`). Until 2026-12-07 `init` wrote 1.4.3 whatever was installed, and the first `doctor` failed on any other release.
- The kit's commands are run as `python .specify/extensions/agentic/scripts/agentic.py`. So `python` has to exist, with PyYAML, wherever you or your coding agent run them. The virtual environment from the README's "Try it in five minutes" will do, or any other. Debian and Ubuntu refuse `pip install` into the system's own Python. The path guard's hook starts the Python that Spec Kit picks when it writes the hook: the project's `.venv` if it has one, else `python3`, else `python`. That Python needs PyYAML as well, or the guard lets every call through and says nothing. Section 3 has a line that shows whether the guard is on. For GitHub Copilot the hook starts `python3` in bash and `python` in PowerShell, whatever the project has. Have that Python on the path before you install: by GitHub's reference Copilot refuses every tool call while the hook's Python is missing. Since release 0.7.1 a guard whose Python has no PyYAML first hands over to the project's own `.venv`, where there is one, and `doctor` says whether the guard is on.
- `specify init --integration claude` looks for the Claude Code program, and stops with "Agent Detection Error" where it is not installed. Install Claude Code first, or add `--ignore-agent-tools` and install it later. With `--integration copilot` it asked for no program when that was tried, on Linux, on 2026-11-26.
- The first line was run on Linux on 2026-11-25. On Windows, what sections 1 to 3 below describe runs in the kit's own pipeline since 2026-11-26, through both install scripts and with the Lite profile, on a runner hosted by GitHub with Spec Kit installed by `pip`. No person is on record as having followed this document on a Windows machine of their own. On macOS the same runs in the kit's pipeline since the change of 2026-12-12, through `install.sh` under the system's own bash, version 3.2, and with the Lite profile, on a runner hosted by GitHub; it first ran on such a runner on 2026-12-08. No person is on record as having followed this document on a Mac of their own.

## 1. Install into a Spec Kit project
```bash
# from the root of a project already set up with `specify init`
bash path/to/agentic-spec-kit/scripts/install.sh . standard     # or lite, or: regulated hipaa
```
```powershell
path\to\agentic-spec-kit\scripts\install.ps1 -Project . -Profile standard      # add -Pack hipaa for regulated
```
Call the script through `bash`, as written. The PowerShell script is for Windows: it writes its paths with backslashes, which PowerShell on Linux or macOS hands to Spec Kit as they are, and it has never been run there. On those systems use the bash script. On Windows there are two PowerShells: Windows PowerShell 5.1 (`powershell`), which every Windows has, and PowerShell 7 (`pwsh`), which someone installs. The script is the kit's own, and the kit's pipeline runs it under each of the two. Until 2026-12-12 the pipeline ran it under PowerShell 7 alone; on that day, when this was written, it had not yet run under Windows PowerShell 5.1, and the pipeline's page on GitHub has the runs since. Spec Kit 1.5.0 says that Windows PowerShell 5.1 is deprecated for its own PowerShell scripts, and its install guide asks for PowerShell 7 or later; those are Spec Kit's scripts, not this one. The PowerShell script first ran on 2026-11-26, on a Windows runner in the kit's own pipeline, with the Lite profile. Since 2026-12-13 a test also runs it there with `regulated` and `-Pack hipaa`, and that passed the same day; with `standard` it has never been run. The script runs ordinary `specify` commands: the `agentic` extension, an optional domain pack, the `agentic-team` extension, the profile preset, the `agentic-gate` step and three workflows (`agentic-sdd`, `agentic-sdd-team`, `agentic-sdd-sequential`).

For Standard and Regulated the script also installs `agentic-system` (the system map and impact analysis), `agentic-quality` (quality packs), `agentic-product` (intake, living specs, duplicates) and `agentic-connect` (trackers, pipelines, notifications). Lite installs none of the four. After installing, draft the map with `agentic.py map discover --write`, give every node an owner, tier and classification, and save it as `system-map/map.yml`. Until that file exists the map checks report "not run".

With a coding agent, the skill `agentic-spec-kit-install` in this repository's `.claude/skills/` does this section and the next two with you. Claude Code and GitHub Copilot both read that folder.

**Before you commit `.specify/`**, look at three things the install leaves there. Seen on 2026-11-26, when the kit was installed into a repository with a pipeline for the first time.

- Python compiles the kit's code where it runs, into `__pycache__` folders. Since 2026-11-27 the install scripts write `.specify/extensions/.gitignore`, which keeps those under `.specify/extensions/` out of git. An ignore file that is already there is left alone. The `agentic-gate` step under `.specify/workflows/steps/` is compiled too, and nothing ignores that folder: Spec Kit's own `.specify/.gitignore` does not, and `specify init --here --force` writes that file again over what you added.
- Spec Kit leaves two empty lock files, `.specify/.step-install.lock` and `.specify/.workflow-install.lock`. They belong to the machine and not to the repository.
- Spec Kit writes the folder each workflow was installed from into `.specify/workflows/workflow-registry.json`, and the install script installs from a folder of yours. So that file holds a path of the machine that ran the install. In a public repository, change the path or leave the file out.

**A repository that Spec Kit never set up.** The script asks only whether `.specify/` exists. Where `specify init` has never run, it still copies the kit's code, and the kit's checks run from there, which is enough for a pipeline. No coding agent gets the kit's commands, and `CK-UPSTREAM-PIN` cannot run, because the file that names the Spec Kit version is written by `specify init`. Since 2026-11-27 the script ends with a note that says so.

**Bundles.** `bundles/` holds one Spec Kit bundle manifest for each profile. Each lists what the script installs for that profile, and Spec Kit's own validator finds each well-formed, at 1.4.3 and at 1.4.8 (`tests/test_releases.py`). A bundle installs by its name from a published release of the kit: "Install by name", below. Spec Kit resolves a bundle's parts only through catalogs, and a release is what carries them. Until 2026-12-07 the three manifests were ones that Spec Kit's validator refused, and they listed less than the script installs.

**Out again.** `docs/remove.md` has the lines that take the kit out of a project, after either way of installing, and says what stays.

**A newer kit, later.** Run the newer kit's script again in the project, with the same profile. It installs every part over what is there. `docs/upgrade.md` has the steps, what the install leaves alone, and what was seen when it was tried.

### Install without a clone
The install scripts read the kit's folder and nothing of git, so the kit does not have to be cloned. GitHub serves the files of a commit as an archive, at `https://github.com/imatiqul/agentic-spec-kit/archive/<commit>.tar.gz` or `.zip`.

```bash
mkdir kit
curl -L https://github.com/imatiqul/agentic-spec-kit/archive/<commit>.tar.gz | tar -xz --strip-components=1 -C kit
bash kit/scripts/install.sh path/to/my-project standard
```
```powershell
Invoke-WebRequest https://github.com/imatiqul/agentic-spec-kit/archive/<commit>.zip -OutFile kit.zip
Expand-Archive kit.zip -DestinationPath .     # makes one folder: agentic-spec-kit-<the commit's full id>
powershell -NoProfile -ExecutionPolicy Bypass -File .\agentic-spec-kit-<the commit's full id>\scripts\install.ps1 -Project path\to\my-project -Profile standard
```
In the last line `pwsh` takes the place of `powershell` where PowerShell 7 is installed; that is the line the kit's pipeline runs.

- `<commit>` is a commit's id, short or full. A commit is a name that stays put; `main` in its place gives whatever `main` holds that minute. A tag stays put too, and on 2026-12-07 the kit has none. Write the commit down in the project: an update starts from it (`docs/upgrade.md`). No file that the install copies names the commit. Since 2026-12-07 `agentic.py --version` prints the kit's version, which every part carries, but two commits between two releases carry the same one.
- The bash lines were run on Linux on 2026-12-07 at 06:17 UTC, for `main` at `3ff6303`, with Spec Kit 1.4.3. The same day both archives of that commit were unpacked: they hold the same files and no `.git` folder, and the walk of sections 1 to 3 of this guide passed from each (`tests/test_install_walk.py`). A test now makes such an archive from the kit's own files and walks the install from it (`tests/test_releases.py`).
- The PowerShell lines were not run. `Invoke-WebRequest` and `Expand-Archive` were never tried on the kit's archive. `install.ps1` from an unpacked archive first runs in the kit's Windows job, with that test. `-ExecutionPolicy Bypass` is how the kit's own tests call the script.

### Install by name
Spec Kit can also fetch the kit itself, with no clone and no archive of yours. That takes a published release of the kit. The [releases page](https://github.com/imatiqul/agentic-spec-kit/releases) lists them; where it lists none, install with the script, as above.

A release holds an archive of each part with its checksum, and one catalog for each of the five kinds of thing Spec Kit installs. From the root of a project set up with `specify init`, add the five catalogs once, then install the profile's bundle by its name. The lines are the same in bash and in PowerShell.

```bash
specify extension catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/extensions.json --name agentic-spec-kit --install-allowed
specify preset catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/presets.json --name agentic-spec-kit --install-allowed
specify workflow catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/workflows.json --name agentic-spec-kit
specify workflow step catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/steps.json --name agentic-spec-kit
specify bundle catalog add https://github.com/imatiqul/agentic-spec-kit/releases/latest/download/bundles.json --id agentic-spec-kit
specify bundle install agentic-lite        # or agentic-standard, or agentic-regulated
specify extension disable agentic-team     # off and on again: Spec Kit then wires the path guard into the agent's settings,
specify extension enable agentic-team      # which a bundle's install leaves out
specify extension add agentic-mcp          # the MCP server, where you want it: no bundle brings it
```

Then go on with section 2. A bundle installs what the script installs for its profile, file for file: `agentic-lite` seven parts, `agentic-standard` eleven, and `agentic-regulated` twelve, the HIPAA pack among them. One difference is Spec Kit's: on Windows it writes a workflow that it gets from a catalog for the first time with Windows line ends, so there the three workflow files have the kit's lines and not the line ends the script leaves. `python .specify/extensions/agentic/scripts/agentic.py --version` says which version of the kit the project has.

- **Adding a catalog changes what the project can see.** Once a project names a catalog for extensions, presets, workflows or steps, Spec Kit reads only that catalog for that kind, in that project: its own catalog and the community's are no longer in the list. `specify extension catalog list`, and the same for the other kinds, shows what the project reads. To have Spec Kit's own as well, add them with the same command: for extensions, `specify extension catalog add https://raw.githubusercontent.com/github/spec-kit/main/extensions/catalog.json --name default --install-allowed`, and the same with `catalog.community.json` and `--name community`, without `--install-allowed`, which leaves the community's catalog for looking and not for installing, as Spec Kit has it. That was tried for extensions on 2026-12-07, with both releases of Spec Kit: `specify extension search` then found the kit's eight extensions and the community's beside them. The other kinds have the same two files under `presets/` and `workflows/` of that address, and `step-catalog.json` and `step-catalog.community.json` under `workflows/`; adding those was not tried. For bundles the kit's catalog stands beside Spec Kit's own.
- **`latest` follows the newest release.** To hold a project to one release, write `download/v<version>` where the lines above say `latest/download`. Tried against the stand-in on 2026-12-07: the project installed from that release, and `specify bundle update` left it there when a newer one was published.
- **Each file is checked.** A catalog gives the SHA-256 of every file it names, and Spec Kit refuses a file that differs. The release's `SHA256SUMS` lists the same checksums. Nothing is signed.
- **The two lines after the bundle's wire the path guard.** The agent team's guard is a command that the coding agent's runtime runs before each tool call: it blocks a file write outside the work in progress. Spec Kit writes such an event into the agent's settings when an extension is added, and a bundle's install leaves that out: after `specify bundle install` alone, `.claude/settings.json` has no hook for the guard, and Spec Kit does not say so; the kit's `doctor` does, since release 0.7.1. Turned off and on again, the extension gets its hook, and `.specify/events.py`, which the hook calls; Spec Kit changes one list of its own beside them, and nothing else. After the install script the hook is there, since the script adds each extension by itself. Seen on 2026-12-14 on Linux, with Spec Kit 1.5.0 and 1.4.3, for Claude Code. Run by hand there, the hook stopped a write to `.specify/agentic/roles.yml`, and the kit's tests of it first ran on Windows and on macOS that day, in the run of pull request 24, and passed; no coding agent's runtime has run the guard yet (`docs/limits.md`). Section 3 has the line that shows whether it is on. For GitHub Copilot the same holds, with the hook in `.github/hooks/speckit.json`: seen later that day on Linux, with both Spec Kit releases.
- **When a line stops with `rate limit exceeded`, run it again.** Nothing was installed; after a bundle's line Spec Kit says so: `No changes were recorded`. For each archive and each workflow of a release, Spec Kit asks GitHub's API twice, first for the release and then for the file. Without a sign-in GitHub answers 60 such requests an hour for one address, which may be an office's or a hosted runner's and shared with others, and a bundle takes 14 (Lite), 22 (Standard) or 24 (Regulated). Refused at the first request of a pair, Spec Kit takes the file from its own address and goes on. Refused at the second, the line ends with `HTTP Error 403: rate limit exceeded`. Run again right away, it finds every first request refused, takes each file from its own address, and installs. On 2026-12-13 two jobs of the kit's release check stopped that way, at one bundle each. With the refusal imitated on Linux at the same requests, the same line run again installed every part, file for file, with Spec Kit 1.5.0 and with 1.4.3. Spec Kit also sends a token that it finds in `GH_TOKEN` or `GITHUB_TOKEN` to GitHub, whose documentation gives a signed-in user 5,000 requests an hour; the kit has not tried that.
- **A newer release, later.** `specify bundle update`; `docs/upgrade.md`, "From a release, by name", has the steps and what can stop it in the first hour.
- **What has been tried.** All of this ran on Linux on 2026-12-07, with Spec Kit 1.4.3 and 1.4.8, against a stand-in for GitHub's release host on the same machine, and a test does so in the kit's own pipeline (`tests/test_release_by_name.py`). On 2026-12-08 that test ran on GitHub: it passed on Linux with Spec Kit 1.4.8, and it passed on Windows with Spec Kit 1.4.3 in the second run of the day, after the first had stopped at the line ends above. Until 2026-12-13 none of it had run against GitHub, since no release was published. That day release 0.7.0 was, and the lines above installed the Lite bundle and the MCP extension, with Spec Kit 1.5.0 and with 1.4.3, and the Standard and Regulated bundles, with 1.5.0, from GitHub itself, on Linux: file for file what the kit has at the tag. The same evening the kit's release check ran for the first time and installed the three bundles from GitHub on macOS, with Spec Kit 1.5.0 and with 1.4.3, on Windows with 1.5.0 and on Linux with 1.4.3: the first installs from GitHub on Windows and on macOS. In its other two jobs one install stopped at GitHub's limit, as the point above on `rate limit exceeded` says. Its second run, later that day, passed in all six jobs: the three systems, each with both Spec Kit releases. On 2026-12-12, when this was written, none of it had run on macOS; since the change of that day the kit's pipeline has a macOS job, which runs the same test, and the pipeline's page on GitHub has its runs. On 2026-12-13 the installs by name ran there for the first time, in the run of pull request 19, and passed, with Spec Kit 1.4.3. For a file on github.com, Spec Kit asks GitHub's API for the release first and takes the address itself when that fails; against a stand-in only the second way can run (`docs/design/release-by-name.md`). On 2026-12-16 release 0.7.1 was published, and the publishing started the release check by itself: the lines above installed the three bundles from GitHub on Linux, Windows and macOS, each with Spec Kit 1.5.0 and with 1.4.3, file for file what the kit has at the tag `v0.7.1`. In three of the six jobs GitHub refused one install for its limit, and the same line, run once more, installed (`docs/limits.md`).

## 2. Configure
```bash
python .specify/extensions/agentic/scripts/agentic.py init --profile standard --repository owner/name
```
```bash
python .specify/extensions/agentic/scripts/agentic.py team init --runtimes claude,copilot,sequential   # name the runtimes you use
```
`team init` copies the agent specs for your profile into `.specify/agentic/agents/` and renders the runtime files. See `docs/adapters/agent-runtime.md` for what each runtime enforces.

Spec Kit puts the kit's commands where the project's coding agent reads them: `.claude/skills/` for Claude Code, `.github/skills/` for GitHub Copilot. Start with `/speckit.agentic.guide`, which says where a change stands and which command to run next.

Then, by hand:
1. List real people and their roles in `.specify/agentic/roles.yml`. Use account names from the enforcement channel. Never list an agent or CI account.
2. Add a CODEOWNERS file that covers `.specify/`.
3. For Standard and Regulated, give each principle in your constitution an id (`P-1`, `P-2`, …) and map it in `.specify/agentic/constitution.map.yml`.
4. Follow `docs/admin-setup.md` for the repository settings.

## 3. Check
```bash
python .specify/extensions/agentic/scripts/agentic.py doctor     # can approvals be trusted here?
python .specify/extensions/agentic/scripts/agentic.py check      # every check for the active profile
python .specify/extensions/agentic/scripts/agentic.py selftest   # prove each check fails on a broken fixture
```
Exit codes: 0 pass, 1 a check failed, 2 a check could not run. In Lite, "could not run" is a warning. A command whose output is piped into a program that stops reading early, such as `head`, ends with 141.

To see that the path guard is on, hand its hook a call that it has to stop. From the project's root, once `init` has run, in bash or another POSIX shell:
```bash
echo '{"tool_name":"Write","tool_input":{"file_path":".specify/agentic/roles.yml"}}' | python3 .specify/events.py speckit.agentic-team.guard pre_tool_use 60; echo $?
```
In PowerShell, on Windows:
```powershell
'{"tool_name":"Write","tool_input":{"file_path":".specify/agentic/roles.yml"}}' | python .specify/events.py speckit.agentic-team.guard pre_tool_use 60; $LASTEXITCODE
```
Start the line with the Python that the hook itself starts. `.claude/settings.json` has the hook's command: where that begins with another word than `python3`, such as `.venv/bin/python` or `python`, write that word in the place of `python3`. Spec Kit picks it when it writes the hook: the project's `.venv` if it has one, else `python3`, else `python`. For GitHub Copilot the hook's command is in `.github/hooks/speckit.json`: its `bash` command is this line's, with `python3`, and its `powershell` command starts `python`.

Where the guard is on, the line says `agentic path guard:` and why the write is stopped, and ends with 2. Where it ends with 0, the guard stops nothing, and there are three such cases. Before `init` has run, the guard judges nothing until the project has its `kit.yml`. Where that Python has no PyYAML, the guard cannot load the kit and lets every call through. In both the line says nothing. Where a hook is left of an extension that is gone (`docs/remove.md`), the line says `Event command 'speckit.agentic-team.guard' not found` if that Python can import Spec Kit, and nothing if it cannot. Where no hook was written, as after `specify bundle install` alone, there is no `.specify/events.py`: `python3` says that it cannot open the file, and ends with 2 as well, so read the words. Where the hook starts the project's `.venv`, it names that Python by a path from the project's root. By Claude Code's reference a hook runs in the folder that the agent is working in, and a hook that ends with another code than 2 does not stop the call: started from another folder, the hook does not find that Python and ends with 127, and the write goes on. That was tried with a shell in the runtime's place. The line is the hook's own command, as Spec Kit 1.4.3 and 1.5.0 write it for Claude Code in a project with no `.venv`; it was run on Linux on 2026-12-14, the kit's tests run it on Linux, Windows and macOS since the run of pull request 24 that day, and no coding agent's runtime has run the hook yet. Under GitHub Copilot one thing differs, by GitHub's reference: a hook that ends with any other code than 0 refuses the call. A hook that cannot start, for want of its Python or because it is started in another folder than the project's root, would then refuse every tool call (`docs/limits.md`). The line for PowerShell starts Python itself, so it prints 2 where the guard is on. A hook's command that PowerShell starts with `-Command` gives 1 back in that case. By GitHub's reference Copilot refuses the call for a 1 as well; a runtime that stops a call for 2 alone, as VS Code's documentation says of its Local harness, would let the write go on (`docs/limits.md`). When this was written, on 2026-12-14, the line for PowerShell had been run nowhere; a test of the kit runs it on Windows, and the pipeline's page on GitHub has the runs since.

Since release 0.7.1 `doctor` says the same of the hook as it stands in the project: whether a hook names the guard, which Python it starts, and whether that Python has PyYAML on this machine. Where it has none, `doctor` says whether the project's own `.venv` has, since the guard then hands over to it. It reports and does not fail for it: the code that `doctor` ends with is that of its checks.

The line for PowerShell first ran on GitHub's Windows runner, on 2026-12-15. Under PowerShell 7 it gave 2. Under Windows PowerShell 5.1 it gave 0 with the guard on: by reports of others that PowerShell puts a byte order mark in front of what it pipes where the console's input code page is UTF-8, and the guard could not read a call behind one. Release 0.7.1's guard reads the call with or without the mark. Since that run `doctor` asks the Python that a shell finds on the path: on Windows it had asked the Python that it ran in (`docs/limits.md`). In the pull request's second run, the same day, the line gave 2 under both PowerShells, and the kit's test noted what each pipes: with the console's input code page 65001, Windows PowerShell 5.1 put the three bytes of a byte order mark in front of the text, and PowerShell 7 put nothing there.

To see a gate decided before you decide one: `python .specify/extensions/agentic/scripts/agentic.py demo`. It works in a throwaway project of its own, where a file plays GitHub, and writes nothing into yours.

## 4. Adopting an existing codebase
```bash
python .specify/extensions/agentic/scripts/agentic.py suppressions              # what is suppressed today
python .specify/extensions/agentic/scripts/agentic.py suppressions --baseline   # a draft baseline to review
```
Fill in an owner and expiry for each group, have it approved in a review, and save it as `.specify/agentic/waivers/baseline.yml`. After that each group's count may only go down.

## 5. Working a spec
| Step | Command |
|---|---|
| Find out where a change stands and what comes next | `/speckit.agentic.guide`, in your coding agent |
| Write the reviewer's page | `agentic.py brief --spec <id> --gate G3 --write` |
| Commit and push the evidence, the brief included, and open a pull request | (git and GitHub) |
| See what a gate needs and the line to paste | `agentic.py gate --spec <id> --gate G3` |
| A human submits the review in the pull request, with that line on a line of its own | (in GitHub, not by an agent) |
| Mirror the review into a decision record | `agentic.py record --spec <id> --gate G3 --change pull/<n>` |
| Build the trace manifest | `agentic.py trace --write` |
| Run the whole lifecycle with gates | `specify workflow run agentic-sdd -i spec="..."` |

Keep that order. The line that `gate` prints is a hash of the evidence files as they are on disk, the brief among them. A reviewer sees only what was pushed. A decision record that names a commit without the brief fails `CK-GATE-RECORD`. `gate` lists the evidence files that are not committed yet.

`record --change` reads the pull request's reviews and takes the decision, the commit, the reviewer and the role from the review that carries the line. It writes nothing when no review carries it. The long form still exists: `--decision approve --commit <sha> --approval <user>:<role>:pull/<n>#review-<id>`.

The line goes into the text of the review. An approval with no text, or with the line somewhere else, records nothing.

A review that is a comment records nothing either, whatever its text holds. On GitHub the author of a pull request cannot approve it, so a person who opened the pull request can only comment on it: see "If you are the only person" below, and the workflow `agentic-open-pull-request`. Where a review carries the line and does not count, `record --change` and `connect mirror` name the review, its state and what to do (`docs/design/late-review.md`, LRV-7 to LRV-9).

**Where the record goes.** Where the default branch dismisses an approval when a commit is pushed (GitHub's branch protection setting "Dismiss stale pull request approvals when new commits are pushed", or `dismiss_stale_reviews_on_push` in a ruleset), any commit pushed onto the pull request dismisses the review it carries, the record's own commit too. `CK-APPROVER` then fails the record: "the review state is DISMISSED, not APPROVED". There are two ways, and the kit takes either (`docs/design/both-ways-to-record.md`, which answers open question 1 of `docs/design/first-gate-on-github.md`). Push the record onto the pull request, and have each reviewer approve again with the same line: the checks accept that later approval in place of the dismissed review, and `record --change` writes nothing again. Or merge the pull request first, then commit the record after the merge, on a branch of its own, and merge that as a change of its own: by hand, or with the connect workflow's job `mirror-after-merge`. `record --change` says so when it can tell. The second way is what worked on the reference repository on 2026-11-27.

**A pull request merged before its review.** Where a pull request was merged with no review that carries the lines, or with the lines in the message of the merge commit, approve it with the lines after the merge: GitHub takes an approval on a merged pull request, and the checks accept it (`docs/design/late-review.md`). A line in the message of a merge commit records nothing; `connect mirror` says where it found one. Then record as after any merge. With `AGENTIC_MIRROR` set to `after-merge` the job `mirror-after-merge` starts again after that review and opens the pull request with the records; otherwise run `record --change pull/<n>` on a branch of its own. Run the job again by hand where the pull request came from a fork, and where the job said that a pull request of records is still open. `extensions/agentic-connect/README.md` says which job to run again in each case.

## 6. Seeing where things stand
| You want | Command |
|---|---|
| Who is needed next, at which gate | `agentic.py report gates` |
| Open exceptions and when they end | `agentic.py report waivers` |
| Requirement to test, per spec | `agentic.py report trace --spec <id>` |
| Flow and agent measures, each with its source | `agentic.py report metrics` |
| What agents cost, by spec and gate | `agentic.py report spend` |
| Everything, as files and one page | `agentic.py report all --out reports --html` |
| The reviewer's one page for a gate | `agentic.py brief --spec <id> --gate G3 --write` |
| The evidence pack for a release | `agentic.py audit-pack --spec <id> --write` |
| Why a line of code exists | `agentic.py why <file>:<line>` |
| One change, whole: origin, gates, versions, tasks, branches and pull requests, and what is open | `agentic.py changeset --spec <id>` |
| One line for each change | `agentic.py report changesets` |
| What was decided inside a change, and what is still open | `agentic.py decision list --spec <id>` |
| What is recorded of the conversation behind a change | `agentic.py product conversation --spec <id>` |
| Where a text is in the code, by component | `agentic.py search "<text>" --spec <id>` |

What each role does with these is in `docs/guide/roles.md`. What the kit does not do is in `docs/limits.md`.

The last five were added on 2026-11-26 and are in [`docs/guide/how-it-works.md`](guide/how-it-works.md#one-change-seen-whole), under "One change, seen whole". A coding agent can ask for most of this through MCP as well: the optional extension `extensions/agentic-mcp` is a read-only server, and its README says how a person adds it.

**If you are the only person.** GitHub does not let the author of a pull request approve it, so with one account you cannot pass a gate on a pull request you opened. `agentic.py init --profile <profile> --open-pr-workflow` also writes `.github/workflows/agentic-open-pull-request.yml`, which opens the pull request as the workflow's own account, so that you may review it. Read the header of that file first. It needs the repository setting "Allow GitHub Actions to create and approve pull requests", and that setting also lets a workflow approve a pull request. The kit's gate never counts such an approval; a branch rule that only counts approvals may. `gates.single_approver_exception` has to be `allowed`, and each record then says that the exception was used. This is how the first gate on GitHub was passed, on the kit's reference repository on 2026-11-27: the workflow opened the pull request, the owner approved it, and the pipeline passed the records (`docs/limits.md`, "Found by the first gate on GitHub"). GitHub then holds the checks of that pull request until a person clicks "Approve workflows to run"; do that before you merge it.

## Lite in one page
Lite needs three gates (G1 spec, G3 plan, G5 implementation), one approver each, and requirements linked to tasks. You edit two files: `roles.yml` and CODEOWNERS. The constitution map, the trace manifest, domain packs, drift detection and the evidence-hash line are not required.
