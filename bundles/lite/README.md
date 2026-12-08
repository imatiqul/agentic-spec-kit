# agentic-lite: the Lite profile as a Spec Kit bundle

This bundle is the Lite profile of agentic-spec-kit, seven parts:

- the extensions `agentic` and `agentic-team`
- the preset `agentic-lite`
- the step `agentic-gate`
- the workflows `agentic-sdd`, `agentic-sdd-team` and `agentic-sdd-sequential`

It is what the kit's install script installs for the profile, file for file, with one difference that is Spec Kit's: on Windows it writes a workflow that it gets from a catalog for the first time with Windows line ends, so there the three workflow files have the kit's lines and not the line ends the script leaves. Every part is pinned at the kit's one version.

**By name, from a published release of the kit.** Add the kit's five catalogs to the project once, with the lines of [the install guide](https://github.com/imatiqul/agentic-spec-kit/blob/main/docs/install.md), "Install by name". Then:

```bash
specify bundle install agentic-lite
```

Spec Kit finds a bundle's parts through catalogs only, and a release carries them. The [releases page](https://github.com/imatiqul/agentic-spec-kit/releases) says whether one is published. Where it lists none, use the script.

**With the script, from a clone or an archive of the kit.** From the root of a project set up with `specify init`:

```bash
bash path/to/agentic-spec-kit/scripts/install.sh . lite
```
```powershell
path\to\agentic-spec-kit\scripts\install.ps1 -Project . -Profile lite
```

Either way, go on with `agentic.py init`, as the install guide says.

What is checked. In `tests/test_releases.py`, Spec Kit's own `specify bundle validate --path bundles/lite --offline` finds the manifest well-formed, and `specify bundle build` makes an artifact of this folder, and the list above is held to the two install scripts. `tests/test_release_by_name.py` installs this bundle by its name through Spec Kit, from a stand-in for GitHub's release host, compares every installed file with the kit's, and walks a newcomer's first steps in that project. The tests run with whichever Spec Kit is installed; on 2026-12-07 they passed on Linux with 1.4.3 and with 1.4.8. No release was published that day, so nothing had been installed from GitHub.

The kit's optional extension, the MCP server, is in no bundle and in no install script. A person adds it; its own README, under `extensions/`, says how.
