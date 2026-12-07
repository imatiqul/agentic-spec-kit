# agentic-standard: the Standard profile as a Spec Kit bundle

This bundle lists what the kit's install scripts install for the Standard profile:

- the extensions `agentic`, `agentic-system`, `agentic-quality`, `agentic-product`, `agentic-connect` and `agentic-team`
- the preset `agentic-standard`
- the step `agentic-gate`
- the workflows `agentic-sdd`, `agentic-sdd-team` and `agentic-sdd-sequential`

**Install the profile with the script, not with this bundle.** From the root of a project set up with `specify init`:

```bash
bash path/to/agentic-spec-kit/scripts/install.sh . standard
```
```powershell
path\to\agentic-spec-kit\scripts\install.ps1 -Project . -Profile standard
```

`specify bundle install agentic-standard` does not work yet. Spec Kit resolves a bundle's parts through catalogs only, and this kit has published none (`docs/limits.md`, "There is no release"; `docs/design/releases.md`).

What is checked, in `tests/test_releases.py`: Spec Kit's own `specify bundle validate --path bundles/standard --offline` finds the manifest well-formed. The tests run with whichever Spec Kit is installed; on 2026-12-07 they passed on Linux with 1.4.3 and with 1.4.8. Offline, the validator cannot tell whether a catalog has the parts, and it says so. The same tests hold the list above to the two install scripts, and each version in `bundle.yml` to the manifest of the part it names.

The kit's optional extension, the MCP server, is in no bundle and in no install script. A person adds it; its own README, under `extensions/`, says how.
