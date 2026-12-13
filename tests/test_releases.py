"""Toward a release (REL-1 to REL-6, docs/design/releases.md).

Each test is named after the acceptance criterion it proves. AC-001 and AC-004 install the kit through the real
Spec Kit, and AC-002 asks upstream's own validator and packager about the three bundles; those are skipped where
`specify` is not installed. The rest read the kit's files. No test reaches the network.

AC-004 passes on the spec alone, before any code of REL-1 to REL-6: the kit installed from an archive already. Its
test holds that, and fails when an install script comes to need the clone.
Run: python -m pytest tests/test_releases.py -q
"""
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_install_walk as walk  # noqa: E402  (the install scripts this system can run, and how to run them)

PROFILES = ("lite", "standard", "regulated")
STRATEGIES = {"append", "prepend", "replace", "wrap"}  # upstream's four: specify_cli/bundles/manifest.py, PRESET_STRATEGIES
MANIFEST = {"extensions": ("extensions", "extension.yml", "extension"), "presets": ("presets", "preset.yml", "preset"),
            "steps": ("steps", "step.yml", "step"), "workflows": ("workflows", "workflow.yml", "workflow")}
# REL-3: what the install scripts install for each profile, in the order they install it.
LITE = ["agentic", "agentic-team"]
FOUR = ["agentic-system", "agentic-quality", "agentic-product", "agentic-connect"]
EXTENSIONS = {"lite": LITE, "standard": [LITE[0], *FOUR, LITE[1]], "regulated": [LITE[0], "agentic-hipaa", *FOUR, LITE[1]]}
STEPS = ["agentic-gate"]
WORKFLOWS = ["agentic-sdd", "agentic-sdd-team", "agentic-sdd-sequential"]
# One file of each part the Lite install copies: where the kit has it, and where it is in a project.
PARTS = [("extensions/agentic/extension.yml", ".specify/extensions/agentic/extension.yml"),
         ("extensions/agentic-team/extension.yml", ".specify/extensions/agentic-team/extension.yml"),
         ("presets/agentic-lite/templates/spec-template.md", ".specify/presets/agentic-lite/templates/spec-template.md"),
         ("steps/agentic-gate/step.yml", ".specify/workflows/steps/agentic-gate/step.yml"),
         *((f"workflows/{name}/workflow.yml", f".specify/workflows/{name}/workflow.yml") for name in WORKFLOWS)]

needs_spec_kit = pytest.mark.skipif(shutil.which("specify") is None, reason="Spec Kit's `specify` program is not installed")


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def bundle(profile: str) -> dict:
    return yaml.safe_load(read(f"bundles/{profile}/bundle.yml"))


def named(profile: str, kind: str) -> list[dict]:
    return (bundle(profile).get("provides") or {}).get(kind) or []


def version_of(kind: str, name: str) -> str:
    """The version a part's own manifest gives."""
    folder, file, key = MANIFEST[kind]
    return str(yaml.safe_load(read(f"{folder}/{name}/{file}"))[key]["version"])


def results(done) -> list[str]:
    """What `check` said of each check, and its last line with the three counts."""
    lines = [line.rstrip() for line in done.stdout.splitlines() if line.strip()]
    found = [" ".join(line.split()) for line in lines if re.match(r"(ok|FAIL|NOT RUN)\s+CK-[A-Z0-9-]+$", line)]
    assert found and re.fullmatch(r"\d+ passed, \d+ failed, \d+ not run", lines[-1]), walk.said(done)
    return [*found, lines[-1]]


# ── REL-1: the install scripts run again ───────────────────────────────────────────

@needs_spec_kit
@pytest.mark.parametrize("installer", walk.installers(), ids=lambda found: found[0])
def test_AC_001_an_install_script_run_again_ends_well_and_leaves_every_part_as_the_kit_has_it(installer, tmp_path):
    _, before, after = installer
    done = walk.run(["specify", "init", "shop", "--integration", "claude", "--non-interactive", "--ignore-agent-tools"], tmp_path)
    assert done.returncode == 0, walk.said(done)
    project = tmp_path / "shop"
    done = walk.run([*before, project, *after], tmp_path)
    assert done.returncode == 0, walk.said(done)
    env = {**os.environ, "GH_CONFIG_DIR": str(tmp_path / "no-gh-sign-in"), "GH_TOKEN": "", "GITHUB_TOKEN": ""}
    done = walk.run([sys.executable, walk.KIT, "init", "--profile", "lite", "--repository", "owner/name"], project, env)
    assert done.returncode == 0, walk.said(done)
    was = results(walk.run([sys.executable, walk.KIT, "check"], project, env))

    # An older kit differs from this one somewhere in each part. Here one file of each part is made to differ.
    for kit_file, installed in PARTS:
        assert (project / installed).read_bytes() == (ROOT / kit_file).read_bytes(), f"the first install did not copy {kit_file}"
        with (project / installed).open("ab") as file:
            file.write(b"\n# left by an older kit\n")

    done = walk.run([*before, project, *after], tmp_path)
    assert done.returncode == 0, walk.said(done)
    for kit_file, installed in PARTS:
        assert (project / installed).read_bytes() == (ROOT / kit_file).read_bytes(), f"{installed} is not as the kit has it"
    listed = walk.run(["specify", "preset", "list"], project)
    assert listed.returncode == 0 and "agentic-lite" in listed.stdout, walk.said(listed)
    assert results(walk.run([sys.executable, walk.KIT, "check"], project, env)) == was


# ── REL-2: bundles that upstream accepts ───────────────────────────────────────────

def test_AC_002_each_bundle_names_its_presets_priority_and_strategy_and_has_a_readme():
    for profile in PROFILES:
        presets = named(profile, "presets")
        assert [entry.get("id") for entry in presets] == [f"agentic-{profile}"], profile
        priority, strategy = presets[0].get("priority"), presets[0].get("strategy")
        assert isinstance(priority, int) and not isinstance(priority, bool) and priority >= 1, (profile, priority)
        assert strategy in STRATEGIES, (profile, strategy)
        readme = ROOT / "bundles" / profile / "README.md"
        assert readme.is_file() and readme.read_text(encoding="utf-8").strip(), f"bundles/{profile} has no README.md, and upstream builds no bundle without one"


@needs_spec_kit
def test_AC_002_upstreams_validator_finds_each_bundle_well_formed_and_its_packager_builds_one(tmp_path):
    for profile in PROFILES:
        done = walk.run(["specify", "bundle", "validate", "--path", ROOT / "bundles" / profile, "--offline"], tmp_path)
        assert done.returncode == 0, (profile, walk.said(done))
    out = tmp_path / "built"
    done = walk.run(["specify", "bundle", "build", "--path", ROOT / "bundles" / "lite", "--output", out], tmp_path)
    assert done.returncode == 0, walk.said(done)
    artifact = out / f"agentic-lite-{bundle('lite')['bundle']['version']}.zip"
    assert artifact.is_file(), sorted(path.name for path in out.glob("*"))
    with zipfile.ZipFile(artifact) as built:
        assert sorted(built.namelist()) == ["README.md", "bundle.yml"]


# ── REL-3: bundles that list what the install scripts install ──────────────────────

def test_AC_003_each_bundle_lists_what_the_install_scripts_install_at_each_parts_own_version():
    for profile in PROFILES:
        assert [entry["id"] for entry in named(profile, "extensions")] == EXTENSIONS[profile], profile
        assert [entry["id"] for entry in named(profile, "presets")] == [f"agentic-{profile}"], profile
        assert [entry["id"] for entry in named(profile, "steps")] == STEPS, profile
        assert [entry["id"] for entry in named(profile, "workflows")] == WORKFLOWS, profile
        for kind in MANIFEST:
            for entry in named(profile, kind):
                assert str(entry.get("version")) == version_of(kind, entry["id"]), (profile, kind, entry["id"])
        assert "agentic-mcp" not in read(f"bundles/{profile}/bundle.yml"), f"{profile}: a person adds agentic-mcp"

    # The other way round: whatever either script names is in the Regulated bundle, so a part added to a script and
    # not to the bundles fails here. A pack and a profile are variables in the scripts; the rest is written out.
    for script in ("scripts/install.sh", "scripts/install.ps1"):
        text = read(script)
        extensions = set(re.findall(r"extensions[/\\](agentic(?:-[a-z]+)*)\"", text))
        assert extensions == set(EXTENSIONS["standard"]), (script, sorted(extensions))
        assert extensions <= {entry["id"] for entry in named("regulated", "extensions")}, script
        assert re.search(r"extensions[/\\]agentic-\$[Pp]ack\"", text), f"{script} installs a pack by its name"
        assert re.search(r"presets[/\\]agentic-\$[Pp]rofile\"", text), f"{script} installs the profile's preset"
        assert set(re.findall(r"workflow step add (agentic-[a-z-]+)", text)) == set(STEPS), script
        assert set(re.findall(r"\bagentic-sdd(?:-[a-z]+)?\b", text)) == set(WORKFLOWS), script


# ── REL-4: an install with no clone ────────────────────────────────────────────────

def kit_tree(tmp: Path) -> tuple[str, dict]:
    """What to archive, and the environment git needs to read it: the commit that is checked out or, where files are
    changed and not committed, the files as they are, so that a change is tried before it is committed. Nothing is
    written into the repository: the objects of changed files go into a folder of the test."""
    env = dict(os.environ)
    changed = walk.run(["git", "status", "--porcelain"], ROOT)
    assert changed.returncode == 0, walk.said(changed)
    if not changed.stdout.strip():
        return "HEAD", env
    objects = walk.run(["git", "rev-parse", "--git-path", "objects"], ROOT)
    assert objects.returncode == 0, walk.said(objects)
    (tmp / "objects").mkdir()
    env.update(GIT_INDEX_FILE=str(tmp / "index"), GIT_OBJECT_DIRECTORY=str(tmp / "objects"),
               GIT_ALTERNATE_OBJECT_DIRECTORIES=str((ROOT / objects.stdout.strip()).resolve()))
    for words in (["read-tree", "HEAD"], ["add", "-A"]):
        done = walk.run(["git", *words], ROOT, env)
        assert done.returncode == 0, walk.said(done)
    tree = walk.run(["git", "write-tree"], ROOT, env)
    assert tree.returncode == 0, walk.said(tree)
    return tree.stdout.strip(), env


@needs_spec_kit
@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(),
                    reason="an archive is made from a git checkout of the kit, and this is none")
def test_AC_004_the_newcomers_walk_passes_from_an_archive_of_the_kit_with_no_clone(tmp_path):
    tree, env = kit_tree(tmp_path)
    archive = tmp_path / "kit.tar"
    # As GitHub's source archive of a commit: the line ends the attributes give, whatever this machine's git would check out.
    done = walk.run(["git", "-c", "core.autocrlf=false", "archive", "--format=tar", "--prefix=agentic-spec-kit/", "-o", archive, tree], ROOT, env)
    assert done.returncode == 0, walk.said(done)
    with tarfile.open(archive) as packed:
        try:
            packed.extractall(tmp_path / "unpacked", filter="data")
        except TypeError:  # a Python from before the filter argument
            packed.extractall(tmp_path / "unpacked")
    kit = tmp_path / "unpacked" / "agentic-spec-kit"
    assert (kit / "scripts" / "install.sh").is_file() and not (kit / ".git").exists()

    own = walk.installers()[0][0]  # this system's own install script; the walk in the checkout tries the other one too
    done = walk.run([sys.executable, "-m", "pytest", "tests/test_install_walk.py", "-q", "-p", "no:cacheprovider", "-k", own], kit)
    assert done.returncode == 0 and re.search(r"\d+ passed", done.stdout) and "skipped" not in done.stdout, walk.said(done)


# ── REL-4, REL-5, REL-6: the documents ─────────────────────────────────────────────

def test_AC_005_the_documents_say_how_to_install_with_no_clone_how_to_update_and_what_is_not_there():
    guide = read("docs/install.md")
    section = re.search(r"^#{2,3} [^\n]*without a clone[^\n]*\n(.*?)(?=^#{2,3} )", guide, re.S | re.M)
    assert section, "docs/install.md has no section on installing without a clone"
    assert "https://github.com/imatiqul/agentic-spec-kit/archive/" in section.group(1)
    assert "docs/upgrade.md" in guide

    assert (ROOT / "docs" / "upgrade.md").is_file(), "there is no docs/upgrade.md"
    upgrade = read("docs/upgrade.md")
    for words in ("specify preset update", ".github/workflows/", "init --force"):
        assert words in upgrade, words

    # What is not there, as it stands since REL-13 (docs/design/release-by-name.md): a bundle now installs by its
    # name from a release. Until then the second sentence was "No bundle installs by its name". Since 2026-12-13 a release
    # is published, and the limits say since when (REL-18).
    limits = read("docs/limits.md")
    for words in ("Until 2026-12-13 no release was published, and the repository had no tag", "Release 0.7.0 is published since that day"):
        assert words in limits, words
