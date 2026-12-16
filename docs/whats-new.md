# What's new

Until 2026-12-16 this was part of the [README](../README.md).

Newest first, for a team that is deciding whether and how to use the kit. Each point names the document that has the details. [`docs/release-notes.md`](release-notes.md) has every change as it was made, with its date.

## Release 0.7.1, published on 2026-12-16

**For a team that works with GitHub Copilot or Claude Code.** The path guard is a command that the coding agent's runtime runs before each tool call. It blocks a file write outside the work in progress, and it judges file-writing tools only: a file that a shell command writes is caught at hand-off and in CI, after it was made. Release 0.7.1 changes the guard in four ways.

- **Copilot's agents are held to their own paths.** The guard reads the agent's name where GitHub Copilot gives it, under `agentType`, as well as under Claude Code's `agent_type`. And where the guard itself fails, for one on a `kit.yml` that cannot be read, it blocks Copilot's write as it blocks Claude Code's. Release 0.7.0 did neither.
- **A call behind a byte order mark is judged.** Where the console's input code page is UTF-8, Windows PowerShell 5.1 puts the bytes `EF BB BF` in front of what it pipes to a program; a run on GitHub's Windows runner showed it on 2026-12-15. Behind them release 0.7.0's guard judged an empty call and let the write through. Release 0.7.1's reads the call as UTF-8, with or without the mark.
- **The guard finds a Python with PyYAML.** Where the Python that the hook starts has none, the guard starts itself once more with the project's own `.venv`, if the project has one.
- **`agentic.py doctor` says whether the guard is on,** for each coding agent the project is set up for: whether a hook names the guard, which Python the hook starts, and whether that Python has PyYAML. On Windows it asks the Python that a shell finds on the path. It reports, and does not fail for it.

A call that is no JSON still passes the guard unjudged, and nothing says so ([`docs/limits.md`](limits.md)).

**For a team that publishes bundles or lists them.** Each bundle's archive is in the release under upstream's file name as well, `agentic-<profile>-0.7.1.zip`, with the same bytes. Each bundle's README says who the bundle is for, how to install it and how to start.

**To move a project from release 0.7.0:**

- Installed by name: `specify bundle update agentic-<profile>`, then `agentic.py doctor` ([`docs/upgrade.md`](upgrade.md#from-a-release-by-name)). Where the project has the MCP server, `specify extension update agentic-mcp` as well: no bundle brings it, and Spec Kit asks before it updates.
- Within an hour of a release, or of the project's last look at the catalogs, the update can stop with 1, since Spec Kit keeps each catalog it has read for an hour. Remove the four cache folders that the upgrade guide names, and run it again.
- Installed with the script: run the script again ([`docs/upgrade.md`](upgrade.md#the-steps)).
- Either way the update leaves the hook as it was, and what the project wrote.

**On Windows,** where PowerShell starts the hook with `-Command`, the guard's refusal, exit code 2, comes back as 1. By GitHub's reference Copilot refuses the write for a 1 as well. In VS Code that holds for a session in the Copilot harness; the Local harness, which VS Code calls deprecated, only warns, and the write goes ahead. The hook's command is Spec Kit's ([`docs/limits.md`](limits.md)).

**What ran.** When the release was published, the release check installed each bundle by its name from GitHub on Linux, Windows and macOS, each with Spec Kit 1.4.3 and with 1.5.0, held every installed file to the tag's and removed the bundle again. Six projects that had installed release 0.7.0 by name were updated to release 0.7.1 against GitHub, on Linux.

## Between the two releases

These are in the repository, and not in a release:

- **[`docs/remove.md`](remove.md)** says how to take the kit out of a project again, and what stays.
- **[`docs/install.md`](install.md#install-by-name)** has, after the bundle's line, the two lines that wire the path guard into the coding agent's settings: `specify extension disable agentic-team`, then `specify extension enable agentic-team`. A bundle's install leaves that out, and does not say so. [Section 3](install.md#3-check) of the guide has a line, for bash and for PowerShell, that shows whether the guard is on.
- **`scripts/check_release.py`** tries a published release where it is published: for each profile a new project, the install guide's catalog lines as they are written, the bundle by its name, every installed file held to the tag's, and the removal. The workflow `release-check.yml` runs it on Linux, Windows and macOS when a release is published, and when a person starts it and names the newest release's tag.

## Release 0.7.0, published on 2026-12-13: the first release

- **The kit installs by its name.** Add the kit's five catalogs to a project once, then run `specify bundle install agentic-lite`, `agentic-standard` or `agentic-regulated` ([`docs/install.md`](install.md#install-by-name)). The kit is in none of upstream's community catalogs. A bundle installs what the install script installs for its profile, file for file, except that on Windows Spec Kit writes the three workflow files with Windows line ends. The install scripts still work.
- **Adding the kit's catalogs takes Spec Kit's own out of the project's lists.** The install guide says how to add them again.
- **A project can be held to one release:** in the catalog lines, `download/v<version>` where they say `latest/download`.
- **Without a sign-in GitHub answers 60 requests an hour for one address,** which an office or a hosted runner may share, and a bundle's install takes up to 24. When a line stops with `rate limit exceeded`, nothing was installed, and the same line, run again, installs.
- **Every part carries one version,** and `agentic.py --version` prints it.
- **Each file is checked against the SHA-256 that its catalog gives,** and the release's `SHA256SUMS` lists the same checksums. Nothing is signed.

## Not seen yet, as of 2026-12-16

- A coding agent's runtime, Claude Code's or GitHub Copilot's, loading the rendered agent files or running the path guard. The guard's command has been run by hand and by the kit's tests.
- A gate approved on GitHub by a reviewer who did not also write the change. On the reference repository one person holds every role.
- Requirements read live from Jira, Azure DevOps or ClickUp, or a notification sent to Slack, Teams or by email. On GitHub, `connect fetch` has read a live issue and a Project.
- The pipeline files for Azure Pipelines and GitLab CI, in those systems.
- A person installing the kit on a Windows machine of their own, as far as the record shows.
- An update by name against GitHub on Windows or on macOS.

[`docs/limits.md`](limits.md) has the full list, and each limit with its date.
