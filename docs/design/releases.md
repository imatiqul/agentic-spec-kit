# Toward a release: an install that runs again, bundles that upstream accepts, and a project moved to a newer kit

- **Phase and date:** Phase 13, the re-evaluation of the kit after the live test; 2026-12-07 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3` (charter D6) and `specify-cli` 1.4.8, the two releases the kit is tested with (`docs/design/upstream-releases.md`); `docs/limits.md`, "There is no release", since 2026-11-25; the reference repository's updates of its copy of the kit: four on its `main`, in November 2026, and a fifth prepared on 2026-12-07
- **Requirement IDs covered:** REL-1 to REL-6, new with this document. They change the two install scripts, the three bundle manifests and the documents, and add one document, `docs/upgrade.md`. No check and no command of the kit changes
- **Assumptions:**
  1. On 2026-12-07 at 05:23 UTC the owner asked for the kit to be re-evaluated and retested, and for what that finds to be completed. This is the second thing it found.
  2. A release is the owner's to make: the tag, its number, and whether the kit is listed in upstream's catalogs. This document makes the kit ready for one and makes none.
  3. Each part of the kit keeps the version its manifest has today. They differ, from `0.1.0` to `0.6.0`, by the slice each part came with, and none has moved since. One number for the whole kit is the owner's decision; this document only holds the bundles to whatever the manifests say.
  4. The Regulated bundle carries the HIPAA pack, as it has since slice 0.1: it is what `install.sh . regulated hipaa` installs. A regulated project without that pack uses the script.
- **Unverified:** nothing here has run on GitHub or on Windows. `install.ps1` was changed by reading; its first run is the Windows job's. Upstream's `bundle validate` and `bundle build` were run on Linux, with Spec Kit 1.4.3 and 1.4.8.
- **Since then:** on 2026-12-07 the owner allowed one version for the kit and a release job, and `docs/design/release-by-name.md` (REL-7 to REL-14) continues this document: every part carries one version, a script builds what a release holds, and a bundle installs by its name from a release. So assumption 3, and the second and third points of "What this does not do", describe the kit as it was when this was written. REL-13 replaced the two sentences that REL-6 had the limits say on those points, and the test of AC-005 holds the new ones.

## Why

Since 2026-11-25 `docs/limits.md` has said: "There is no release. The repository has no tag, the install needs a clone and points Spec Kit at folders inside it, and no document says how to move a project to a newer kit." On 2026-12-07 each part of that sentence was tried (sources 1 to 4).

1. **The install script fails when it is run a second time.** In a project that `specify init` set up, `scripts/install.sh . lite` ends with 0 the first time. Run again, as a project does to take a newer kit, it replaces the extensions and then stops with 1: "Preset 'agentic-lite' is already installed." The gate step and the three workflows after that line are not refreshed. Seen with Spec Kit 1.4.3 and with 1.4.8. The reference repository never met this: Spec Kit did not set it up, and its updates delete the preset folder each time.
2. **The three bundles are not valid, and never were.** Upstream's own validator, at 1.4.3 and at 1.4.8, says of each: "preset 'agentic-lite' must declare an integer 'priority'" and "has invalid strategy 'None'". No test of the kit read them with upstream. The install guide says that bundles cannot be installed "yet" for want of a catalog; it did not know they were refused before that.
3. **The bundles list less than the install scripts install.** Each names one extension, `agentic` (and `agentic-hipaa` for Regulated), and one workflow. The scripts install `agentic-team` for every profile, four more extensions for Standard and Regulated, and three workflows. `install.sh` says in its first lines that it "runs the same installs a bundle would".
4. **An install without a clone already works, and no document says so.** GitHub serves the source of any commit as an archive, a `.tar.gz` or a `.zip`. Downloaded with `curl` and unpacked, each archive of `main` at `3ff6303` holds the same files and no `.git` folder, and the newcomer's walk passes from each: 5 passed, with Spec Kit 1.4.3. The same holds for a tag once there is one.
5. **The steps of an update live in the commit messages of another repository.** The reference repository has taken a newer kit four times, and a fifth update is prepared. What was run, what to compare afterwards and what to leave alone was worked out there each time, and is written nowhere in this one.

What upstream offers for shipping an extension was read too (source 5): catalogs, which are JSON files at an HTTPS address, with one archive and one checksum per entry; and bundles, which resolve every part through those catalogs and through nothing else. The kit has eight extensions, three presets, three workflows and a step in one repository, so a release in that form needs an archive of each and five catalogs. That is not built here; "What this does not do" says what it would take.

## What changes

**The install scripts can be run again.** Where the profile's preset is installed already, they update it in place with `specify preset update`; everything else they did before installs over what is there.

**The bundles are valid and complete.** Each names the preset's priority and strategy, lists what the scripts install for its profile, pins each part at the version that part's manifest has, and has a README, which upstream's `bundle build` asks for. Tests hold all of it, with upstream's validator where Spec Kit is installed.

**The documents say how to install without a clone and how to move a project to a newer kit.** The second is a new document, written from the reference repository's updates.

## Requirements

| ID | Requirement |
|---|---|
| REL-1 | `scripts/install.sh` and `scripts/install.ps1` end with 0 when they are run again on a project they have installed into, with the same profile, and leave every part of the kit as the kit's folder has it: where `.specify/presets/agentic-<profile>` exists, they run `specify preset update agentic-<profile> --dev <folder>` and not `specify preset add`. They say nothing else of a second run and change no other step. |
| REL-2 | Each of `bundles/lite`, `bundles/standard` and `bundles/regulated` holds a `bundle.yml` that upstream's validator finds well-formed: its preset declares `priority: 10`, which is upstream's default, and `strategy: "wrap"`, which is how the kit's presets take the spec template. Each folder holds a `README.md`, so that `specify bundle build` makes an artifact of it. |
| REL-3 | Each bundle lists what the install scripts install for its profile: `agentic` and `agentic-team` for Lite; those two and `agentic-system`, `agentic-quality`, `agentic-product` and `agentic-connect` for Standard; those six and `agentic-hipaa` for Regulated; and for each the profile's preset, the step `agentic-gate` and the three workflows. `agentic-mcp` is in no bundle: a person adds it. Each part is pinned at the version its own manifest gives. A test fails when a bundle and the scripts, or a pin and a manifest, differ. |
| REL-4 | The install guide says how to install the kit from GitHub's source archive of a commit or a tag, with no clone and no git, for bash and for PowerShell, and says which of the two was run. A test makes an archive of the kit as `git archive` gives it, unpacks it, and walks the newcomer's path from there, where Spec Kit and a git checkout of the kit are both present. |
| REL-5 | `docs/upgrade.md` says how a project moves to a newer kit: get the newer kit, run the install script again with the same profile on a branch, look at what the install does not touch (the workflows that `init` copied once, the settings, the rendered agent files), run the kit's checks before and after and compare, and commit the update on its own. It says what the reference repository's updates showed, and what was never tried: a whole change of profile, and an update on Windows. |
| REL-6 | `docs/limits.md`, the install guide, the README and the release notes say what exists now and what does not: no tag, no catalog, no bundle that installs by its name, no listing in upstream's community catalogs, and one version per part that has not moved since the slice it came with. |

## Acceptance criteria

- **AC-001** (verifies REL-1, with Spec Kit installed): Given a new project with the Lite profile installed by an install script, When the same script runs again, Then it ends with 0, the preset `agentic-lite` is still installed, and `check` gives the same results as before. This holds for each install script the system can run.
- **AC-002** (verifies REL-2): Then each bundle's preset has an integer priority of 1 or more and one of upstream's four strategies, and each bundle folder has a README. Given Spec Kit installed, When `specify bundle validate --path <bundle> --offline` runs, Then it ends with 0 for each bundle; and When `specify bundle build` runs on the Lite bundle, Then it writes `agentic-lite-<version>.zip`.
- **AC-003** (verifies REL-3): Then each bundle's extensions, preset, step and workflows are those named in REL-3; every part a bundle names is pinned at the version in that part's manifest; every extension, preset, step and workflow that either install script names is in the Regulated bundle; and no bundle names `agentic-mcp`.
- **AC-004** (verifies REL-4, with Spec Kit installed and in a git checkout): Given an archive of the kit's committed files, unpacked into a folder with no `.git`, When the newcomer's walk runs from that folder, Then it passes.
- **AC-005** (verifies REL-4, REL-5, REL-6): Then the install guide has a section on installing without a clone that names GitHub's archive address; `docs/upgrade.md` names `specify preset update`, the workflows that `init` copied, and `init --force` as what not to run; and `docs/limits.md` says that the repository has no tag and that no bundle installs by its name.

## What this does not do

- **It makes no release.** No tag, no number, no release notes for one. Those are the owner's.
- **It does not give the kit one version.** `agentic` is `0.1.0`, `agentic-system` `0.2.0`, `agentic-team` `0.3.0`, `agentic-quality` `0.4.0`, `agentic-product` `0.5.0`, `agentic-connect` `0.6.0`, and none has moved while the code changed. A project cannot tell from a manifest which kit it has; the reference repository records the commit in its own notes.
- **It does not make a bundle installable by its name.** Upstream resolves a bundle's parts through catalogs only. For `specify bundle install agentic-lite` to work with no clone, a release would publish an archive of each of the fifteen parts with its checksum, a catalog for extensions, presets, workflows, steps and bundles at HTTPS addresses, and a person would add those five catalogs once. Upstream's community catalogs take one entry per part, by an issue in upstream's repository, and list without endorsing.
- **It does not change what a second install leaves behind**: Spec Kit's two lock files, the machine's path in `workflow-registry.json`, and compiled Python outside `.specify/extensions/`. The install guide names them.
- **It does not move a project between profiles.** Run with another profile, the script adds that profile's preset beside the old one, at the same priority, and Spec Kit breaks the tie by the preset's id.
- **It does not update the workflows `init` copied into `.github/workflows/`.** The upgrade guide says how to compare them with their templates.

## Decisions made here that are the owner's to change

1. The Regulated bundle keeps the HIPAA pack.
2. The bundles pin each part at its manifest's version, whatever that is, and this document moves none.
3. Catalogs and archives are described and not built. They can be built once the first release has a number.

## Sources

1. The kit with UPR-1 to UPR-5 in place, which is the commit before this document, on Linux, on 2026-12-07 between 05:50 and 06:10 UTC: `scripts/install.sh . lite` run twice in a project made by `specify init shop --integration claude --non-interactive --ignore-agent-tools`, with Spec Kit 1.4.3 and with 1.4.8; and `specify bundle validate --path bundles/<profile> --offline` for the three bundles, with both; and `scripts/install.sh . standard` run after `scripts/install.sh . lite` in one project, with 1.4.8.
2. `https://github.com/imatiqul/agentic-spec-kit/archive/3ff63033cac41bcc802328d70889ee2cc630e057.tar.gz` and the same address ending in `.zip`, downloaded with `curl` on 2026-12-07 at 06:06 UTC, the first unpacked with `tar` and the second with Python's `zipfile`; `python -m pytest tests/test_install_walk.py -q` from each unpacked folder, with Spec Kit 1.4.3. PowerShell's `Expand-Archive` was not run.
3. `imatiqul/azure-ai-cloud-healthcare`: the commits on its `main` that took a newer kit, `ad978fa`, `dbe0185`, `e7987ab` and `5437856`, and `85174f0`, prepared on 2026-12-07 and not pushed; and the scripts that made the last three.
4. `docs/install.md` and `scripts/install.sh` as `main` has them at `3ff6303`.
5. Spec Kit 1.4.8 as `pip` installs it: `specify_cli/bundles/` (the manifest's rules, the packager, how a part resolves), `specify_cli/catalogs.py` (a catalog's address must be HTTPS), and the two bundle catalogs it ships.
