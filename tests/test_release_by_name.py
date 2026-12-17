"""A release that installs by name (REL-7 to REL-14, docs/design/release-by-name.md).

Each test is named after the acceptance criterion it proves. AC-001 to AC-004 run the two scripts under `scripts/` and
read what they write; AC-008 and AC-009 read the documents. AC-007 reads the release workflow and, where bash, git and
sha256sum are there, runs the scripts of its steps one by one, with a stand-in for `gh` and one for the tests. That is
a rehearsal. The workflow itself first ran on GitHub on 2026-12-13, for release 0.7.0 (REL-17); what stops it has run
in the rehearsal alone. The rehearsal holds the files that `gh` is called with and not their order, which is the
shell's and follows the system's locale (MAC-9).

AC-005, AC-006 and AC-010 install the kit by name through the real Spec Kit, from a stand-in for GitHub's release host that
runs inside the test, on 127.0.0.1: the same paths, the same two redirects, files served the same way. Its certificate
is made by `openssl` for the run and trusted by that run alone; no key is kept in the repository. Every proxy setting
points where nothing listens, so no address but the stand-in's can be reached. The three are skipped where `specify` or
`openssl` is missing. What the stand-in cannot stand for: for an address on github.com, Spec Kit asks GitHub's API for
the file first, and downloads from the address itself only when that fails. Here it is the second way that runs.

On Windows, Spec Kit writes a workflow that it installs from a catalog for the first time with Windows line ends (REL-15).
There an installed workflow is held to the kit's bytes or to the same lines with CR LF ends, and to nothing else; AC-011
holds that comparison, and what a test says of a file that is not the kit's.

Run: python -m pytest tests/test_release_by_name.py -q
"""
import base64
import codecs
import ctypes
import hashlib
import http.server
import importlib.util
import inspect
import io
import json
import os
import re
import shlex
import shutil
import ssl
import struct
import subprocess
import sys
import tarfile
import threading
import warnings
import zipfile
import zlib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_install_walk as walk  # noqa: E402  (the newcomer's walk, and how to run a command)
import test_releases as before    # noqa: E402  (what each profile installs, and an archive of the kit's files)
import test_team as team          # noqa: E402  (the fixture with the agent team and a spec with a task list)

run, said = walk.run, walk.said

REPOSITORY = "https://github.com/imatiqul/agentic-spec-kit"
SET_VERSION = ROOT / "scripts" / "set_version.py"
BUILD = ROOT / "scripts" / "build_release.py"
WORKFLOWS_OF_THE_PIPELINE = ROOT / ".github" / "workflows"
RELEASE = WORKFLOWS_OF_THE_PIPELINE / "release.yml"
KIT = ROOT / "extensions" / "agentic" / "scripts" / "agentic.py"

# What a release is built from. A part added to the kit is added here, or the tests below fail.
BUILT_FROM = ("extensions", "presets", "workflows", "steps", "bundles")
EXTENSIONS = ["agentic", "agentic-connect", "agentic-hipaa", "agentic-mcp", "agentic-product", "agentic-quality",
              "agentic-system", "agentic-team"]
PRESETS = ["agentic-lite", "agentic-regulated", "agentic-standard"]
WORKFLOWS = sorted(before.WORKFLOWS)
STEP = "agentic-gate"
BUNDLES = {"agentic-lite": "lite", "agentic-regulated": "regulated", "agentic-standard": "standard"}   # id: its folder
KINDS = ("extensions", "presets", "workflows", "steps", "bundles")
PLACES, FILES = 64, 25   # how many places hold a version of a part, and in how many files
THREE_NUMBERS = r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
# The project's copies of the catalogs, which Spec Kit keeps for an hour (REL-11).
CACHES = (".specify/extensions/.cache", ".specify/presets/.cache", ".specify/workflows/.cache", ".specify/workflows/steps/.cache")


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def kit_version(root: Path = ROOT) -> str:
    """The version the kit's core package gives."""
    text = (root / "extensions" / "agentic" / "scripts" / "agentic_kit" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'^__version__ = "([^"]+)"', text, re.M).group(1)


def versions(root: Path) -> list[tuple[str, str, str]]:
    """Every place under `root` that holds a version of a part: (file, what it is, what it says). The manifests are
    read as YAML and not with the patterns of set_version.py, so a place that script misses is still found here."""
    found = []
    for path in sorted(root.glob("extensions/*/extension.yml")):
        rel, manifest = path.relative_to(root).as_posix(), load(path)
        found.append((rel, "the extension", str(manifest["extension"]["version"])))
        for needed in (manifest.get("requires") or {}).get("extensions") or []:
            if str(needed["id"]).startswith("agentic"):
                found.append((rel, f"requires {needed['id']}", str(needed["version"])))
    for folder, key in (("presets", "preset"), ("workflows", "workflow"), ("steps", "step"), ("bundles", "bundle")):
        for path in sorted(root.glob(f"{folder}/*/{key}.yml")):
            rel, manifest = path.relative_to(root).as_posix(), load(path)
            found.append((rel, f"the {key}", str(manifest[key]["version"])))
            for kind, entries in ((manifest.get("provides") or {}).items() if key == "bundle" else ()):
                found.extend((rel, f"lists {entry['id']} under {kind}", str(entry["version"])) for entry in entries or [])
    for path in sorted(root.glob("extensions/*/scripts/*/__init__.py")):
        match = re.search(r'^__version__ = "([^"]+)"', path.read_text(encoding="utf-8"), re.M)
        if match:
            found.append((path.relative_to(root).as_posix(), "the package", match.group(1)))
    return found


def not_at(version: str, found: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The places that do not say `version`, or that version or later where one extension requires another."""
    return [(rel, what, says) for rel, what, says in found if says != (f">={version}" if what.startswith("requires ") else version)]


def copy_of_the_kit(tmp: Path, compiled: bool = False) -> Path:
    """The folders a release is built from and the scripts, copied, with what Python compiled left behind unless asked for."""
    kit = tmp / "kit"
    for folder in (*BUILT_FROM, "scripts"):
        shutil.copytree(ROOT / folder, kit / folder, ignore=None if compiled else shutil.ignore_patterns("__pycache__", "*.pyc"))
    return kit


def files_of(folder: Path) -> dict[str, Path]:
    """A part's files by their path in it, without what Python or a file manager leaves beside them."""
    return {path.relative_to(folder).as_posix(): path for path in sorted(folder.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and path.name != ".DS_Store"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def release_files(version: str) -> list[str]:
    """The name of every file a release holds."""
    return sorted([*(f"extension-{name}-{version}.zip" for name in EXTENSIONS), *(f"preset-{name}-{version}.zip" for name in PRESETS),
                   *(f"workflow-{name}-{version}.yml" for name in WORKFLOWS), f"step-{STEP}-{version}-step.yml",
                   f"step-{STEP}-{version}-init.py", *(f"bundle-{name}-{version}.zip" for name in BUNDLES),
                   *(f"{name}-{version}.zip" for name in BUNDLES),   # the same archive under upstream's name for a bundle's file (REL-50)
                   *(f"{kind}.json" for kind in KINDS), "SHA256SUMS"])


def not_the_release(files: list[str], version: str) -> list[str]:
    """What a list of files has too few of, too many of or more than once, held against the files of a release under
    `dist/`. Empty when each file of the release is there once and nothing else is.

    The order is not held. The release workflow hands `dist/*` to `gh`, and the shell lists the files in the order of
    the system's locale: `SHA256SUMS` first on GitHub's Linux runner, and after `presets.json` on macOS, where the
    rehearsal first ran on 2026-12-13 (MAC-9, docs/design/macos-job.md)."""
    release = [f"dist/{name}" for name in release_files(version)]
    return ([f"missing: {name}" for name in release if name not in files]
            + [f"not a file of the release: {name}" for name in sorted(set(files)) if name not in release]
            + [f"{files.count(name)} times: {name}" for name in sorted(set(files)) if files.count(name) > 1])


def build(kit: Path, out: Path, *more) -> Path:
    """A release built by the scripts of `kit` from the files of `kit`."""
    done = run([sys.executable, kit / "scripts" / "build_release.py", "--out", out, *more], kit)
    assert done.returncode == 0, said(done)
    return out


@pytest.fixture(scope="module")
def workshop(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("release")


def built(workshop: Path) -> Path:
    """A release of the kit's files as they are, with GitHub's addresses; built once for the tests that read it."""
    out = workshop / "out"
    return out if out.is_dir() else build(ROOT, out)


# ── REL-7: one version ──────────────────────────────────────────────────────────────

def test_AC_001_every_part_carries_the_kits_one_version_and_requires_the_others_at_it_or_later():
    for folder, names in (("extensions", EXTENSIONS), ("presets", PRESETS), ("workflows", WORKFLOWS), ("steps", [STEP]),
                          ("bundles", sorted(BUNDLES.values()))):
        assert sorted(path.name for path in (ROOT / folder).iterdir() if path.is_dir()) == names, folder
    version = kit_version()
    assert re.fullmatch(THREE_NUMBERS, version), version
    found = versions(ROOT)
    assert (len(found), len({rel for rel, _, _ in found})) == (PLACES, FILES), "the places that hold a version of a part"
    assert not not_at(version, found)
    done = run([sys.executable, SET_VERSION, "--check"], ROOT)
    assert done.returncode == 0 and version in done.stdout, said(done)


def test_AC_001_set_version_writes_every_place_and_nothing_else_and_its_check_names_a_place_that_differs(tmp_path):
    kit = copy_of_the_kit(tmp_path)
    script = kit / "scripts" / "set_version.py"
    done = run([sys.executable, script, "9.8.7"], kit)
    assert done.returncode == 0, said(done)
    found = versions(kit)
    assert len(found) == PLACES and not not_at("9.8.7", found), not_at("9.8.7", found)
    assert run([sys.executable, script, "--check"], kit).returncode == 0

    # Nothing but those places changed: in each file as many lines differ as it has places, and no file elsewhere differs.
    places = {rel: sum(1 for file, _, _ in found if file == rel) for rel, _, _ in found}
    for folder in (*BUILT_FROM, "scripts"):
        for rel, path in files_of(ROOT / folder).items():
            was, now = path.read_text(encoding="utf-8").split("\n"), (kit / folder / rel).read_text(encoding="utf-8").split("\n")
            assert len(was) == len(now), f"{folder}/{rel}"
            assert sum(1 for a, b in zip(was, now) if a != b) == places.get(f"{folder}/{rel}", 0), f"{folder}/{rel}"
    assert b"\r" not in (kit / "extensions" / "agentic" / "extension.yml").read_bytes(), "line ends stay as they were"

    manifest = kit / "presets" / "agentic-lite" / "preset.yml"
    text = manifest.read_text(encoding="utf-8")
    assert text.count('version: "9.8.7"') == 1
    manifest.write_text(text.replace('version: "9.8.7"', 'version: "9.8.6"'), encoding="utf-8", newline="\n")
    done = run([sys.executable, script, "--check"], kit)
    assert done.returncode == 1, said(done)
    assert "presets/agentic-lite/preset.yml" in done.stdout.replace("\\", "/") and "9.8.6" in done.stdout, said(done)

    # A manifest whose version no longer stands where the script looks is named too: its check does not pass over it.
    manifest.write_text(text.replace("preset:\n", "preset:   \n"), encoding="utf-8", newline="\n")
    assert load(manifest)["preset"]["version"] == "9.8.7", "the same manifest, to whoever reads YAML"
    done = run([sys.executable, script, "--check"], kit)
    assert done.returncode == 1 and "presets/agentic-lite/preset.yml" in (done.stdout + done.stderr).replace("\\", "/"), said(done)
    manifest.write_text(text, encoding="utf-8", newline="\n")

    held = {rel: path.read_bytes() for rel, path in files_of(kit).items()}
    for wrong in (["9.8"], ["v9.8.7"], ["9.8.7-rc1"], ["9.08.7"], ["latest"], [""], [], ["9.8.6", "--check"]):
        done = run([sys.executable, script, *wrong], kit)
        assert done.returncode == 2, (wrong, said(done))
        assert {rel: path.read_bytes() for rel, path in files_of(kit).items()} == held, f"`{' '.join(wrong)}` changed a file"


# ── REL-8: the kit says which kit it is ─────────────────────────────────────────────

def test_AC_002_the_kit_prints_its_version():
    done = run([sys.executable, KIT, "--version"], ROOT)
    assert done.returncode == 0 and done.stdout.strip() == f"agentic-spec-kit {kit_version()}", said(done)


# ── REL-9: what a release holds, and the same bytes from the same files ─────────────

def test_AC_003_a_release_holds_one_file_for_each_part_five_catalogs_and_the_checksums(workshop):
    out, version = built(workshop), kit_version()
    names = release_files(version)
    assert len(names) == 28 and sorted(path.name for path in out.iterdir()) == names
    # GitHub renames a file attached to a release when its name has other characters than these, and does not say which.
    assert all(re.fullmatch(r"[A-Za-z0-9.-]+", name) and name[0].isalnum() and name[-1].isalnum() for name in names), names

    for kind, ids, manifest in (("extension", EXTENSIONS, "extension.yml"), ("preset", PRESETS, "preset.yml")):
        for name in ids:
            part = files_of(ROOT / f"{kind}s" / name)
            with zipfile.ZipFile(out / f"{kind}-{name}-{version}.zip") as packed:
                assert manifest in packed.namelist(), f"{name}: the manifest is at the root of the archive"
                assert packed.namelist() == sorted(part), f"{name}: the part's files, and no others, in one order"
                for info in packed.infolist():
                    assert packed.read(info) == part[info.filename].read_bytes(), (name, info.filename)
                    assert (info.compress_type, info.date_time) == (zipfile.ZIP_STORED, (1980, 1, 1, 0, 0, 0)), (name, info.filename)
    for name, folder in BUNDLES.items():
        with zipfile.ZipFile(out / f"bundle-{name}-{version}.zip") as packed:
            assert packed.namelist() == ["README.md", "bundle.yml"], name
            for file in packed.namelist():
                assert packed.read(file) == (ROOT / "bundles" / folder / file).read_bytes(), (name, file)
    for name in WORKFLOWS:
        assert (out / f"workflow-{name}-{version}.yml").read_bytes() == (ROOT / "workflows" / name / "workflow.yml").read_bytes(), name
    for attached, file in (("step.yml", "step.yml"), ("init.py", "__init__.py")):
        assert (out / f"step-{STEP}-{version}-{attached}").read_bytes() == (ROOT / "steps" / STEP / file).read_bytes(), file

    sums = (out / "SHA256SUMS").read_bytes()
    assert sums.endswith(b"\n") and b"\r" not in sums
    assert sums.decode("utf-8").splitlines() == [f"{sha256(out / name)}  {name}" for name in names if name != "SHA256SUMS"]

    # A folder that holds files is not built into: a release is these files and no others.
    held = {path.name: path.read_bytes() for path in out.iterdir()}
    done = run([sys.executable, BUILD, "--out", out], ROOT)
    assert done.returncode == 2 and "not empty" in done.stderr, said(done)
    assert {path.name: path.read_bytes() for path in out.iterdir()} == held


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(),
                    reason="an archive is made from a git checkout of the kit, and this is none")
def test_AC_003_an_archive_of_the_commit_gives_the_same_bytes_as_the_checkout_whatever_the_file_times(workshop, tmp_path):
    out = built(workshop)
    tree, env = before.kit_tree(tmp_path)
    archive = tmp_path / "kit.tar"
    done = run(["git", "-c", "core.autocrlf=false", "archive", "--format=tar", "--prefix=agentic-spec-kit/", "-o", archive, tree], ROOT, env)
    assert done.returncode == 0, said(done)
    with tarfile.open(archive) as packed:
        try:
            packed.extractall(tmp_path / "unpacked", filter="data")
        except TypeError:  # a Python from before the filter argument
            packed.extractall(tmp_path / "unpacked")
    kit = tmp_path / "unpacked" / "agentic-spec-kit"
    assert not (kit / ".git").exists()
    for path in kit.rglob("*"):
        os.utime(path, (946684800, 946684800))   # the first second of the year 2000: not when the checkout's files were written
    again = build(kit, tmp_path / "again")
    assert sorted(path.name for path in again.iterdir()) == sorted(path.name for path in out.iterdir())
    differ = [path.name for path in sorted(out.iterdir()) if path.read_bytes() != (again / path.name).read_bytes()]
    assert not differ, f"not the same bytes from the checkout and from an archive of it: {differ}"


def stored_zip(entries: list[tuple[str, bytes]]) -> bytes:
    """A zip of stored files, written out from the format itself: what every system and every Python must give."""
    out, central = b"", b""
    for name, data in entries:
        crc, size, raw = zlib.crc32(data), len(data), name.encode("utf-8")
        local = struct.pack("<4s5H3I2H", b"PK\x03\x04", 20, 0, 0, 0, 0x21, crc, size, size, len(raw), 0) + raw
        central += struct.pack("<4s6H3I5H2I", b"PK\x01\x02", 0x0314, 20, 0, 0, 0, 0x21, crc, size, size, len(raw), 0, 0, 0, 0,
                               0o100644 << 16, len(out)) + raw
        out += local + data
    return out + central + struct.pack("<4s4H2IH", b"PK\x05\x06", 0, 0, len(entries), len(entries), len(central), len(out), 0)


def test_AC_003_a_folder_of_two_fixed_files_gives_one_fixed_zip_on_every_system(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_release

    folder = tmp_path / "part"
    (folder / "sub").mkdir(parents=True)
    (folder / "sub" / "b.txt").write_bytes(b"two\n")
    (folder / "a.txt").write_bytes(b"one\n")
    (folder / "__pycache__").mkdir()
    (folder / "__pycache__" / "a.cpython-312.pyc").write_bytes(b"compiled here, and no part of the kit")
    (folder / "__pycache__" / "a.cpython-312.pyc.140234").write_bytes(b"what Python leaves when it is stopped while it compiles")
    (folder / "sub" / "b.pyc").write_bytes(b"compiled beside its source")
    (folder / "sub" / ".DS_Store").write_bytes(b"left by a file manager")
    os.utime(folder / "a.txt", (1700000000, 1700000000))
    build_release.archive(folder, tmp_path / "part.zip")
    data = (tmp_path / "part.zip").read_bytes()
    assert data == stored_zip([("a.txt", b"one\n"), ("sub/b.txt", b"two\n")])
    assert hashlib.sha256(data).hexdigest() == "737d6b8735e9ffa71191bd1eda03009282c2bfef01dbb743338958dced77960c"


def test_AC_003_no_release_is_built_while_the_parts_versions_differ(tmp_path):
    kit = copy_of_the_kit(tmp_path)
    manifest = kit / "workflows" / "agentic-sdd" / "workflow.yml"
    text = manifest.read_text(encoding="utf-8")
    changed = re.sub(r'(?m)^(  version: )"[^"]+"', r'\1"99.0.0"', text, count=1)
    assert changed != text
    manifest.write_text(changed, encoding="utf-8", newline="\n")
    out = tmp_path / "out"
    done = run([sys.executable, kit / "scripts" / "build_release.py", "--out", out], kit)
    assert done.returncode == 1, said(done)
    assert "workflows/agentic-sdd/workflow.yml" in (done.stdout + done.stderr).replace("\\", "/") and "99.0.0" in done.stdout + done.stderr, said(done)
    assert not out.exists() or not list(out.iterdir()), "no catalog and no archive is written"


# ── REL-10: the catalogs ────────────────────────────────────────────────────────────

def catalogs_of(out: Path) -> dict[str, dict]:
    return {kind: json.loads((out / f"{kind}.json").read_text(encoding="utf-8")) for kind in KINDS}


def test_AC_004_each_catalog_lists_every_part_of_its_kind_with_the_address_and_checksum_of_its_built_file(workshop, tmp_path):
    out, version = built(workshop), kit_version()
    files, latest = f"{REPOSITORY}/releases/download/v{version}", f"{REPOSITORY}/releases/latest/download"
    catalogs = catalogs_of(out)
    for kind, catalog in catalogs.items():
        assert list(catalog) == ["schema_version", "catalog_url", kind], f"{kind}: no date, so two builds of the same files are the same"
        assert (catalog["schema_version"], catalog["catalog_url"]) == ("1.0", f"{latest}/{kind}.json")
        assert (out / f"{kind}.json").read_bytes().endswith(b"}\n") and b"\r" not in (out / f"{kind}.json").read_bytes()
        for name, entry in catalog[kind].items():
            assert (entry["id"], entry["version"], entry["repository"]) == (name, version, REPOSITORY), (kind, name)
            assert all(isinstance(entry.get(field), str) and entry[field] for field in ("name", "description", "author", "license")), (kind, name)
            assert entry.get("verified", False) is False, f"{kind} {name}: verified is upstream's word to give"

    for kind, ids, folder in (("extension", EXTENSIONS, "extensions"), ("preset", PRESETS, "presets")):
        assert list(catalogs[folder][folder]) == ids
        for name, entry in catalogs[folder][folder].items():
            manifest, file = load(ROOT / folder / name / f"{kind}.yml"), f"{kind}-{name}-{version}.zip"
            assert (entry["download_url"], entry["sha256"]) == (f"{files}/{file}", sha256(out / file)), name
            assert (entry["name"], entry["description"], entry["requires"]) == (manifest[kind]["name"], manifest[kind]["description"], manifest["requires"]), name
    needs = {needed["id"]: needed["version"] for needed in catalogs["extensions"]["extensions"]["agentic-connect"]["requires"]["extensions"]}
    assert needs == {"agentic": f">={version}", "agentic-product": f">={version}"}

    assert list(catalogs["workflows"]["workflows"]) == WORKFLOWS
    for name, entry in catalogs["workflows"]["workflows"].items():
        manifest, file = load(ROOT / "workflows" / name / "workflow.yml"), f"workflow-{name}-{version}.yml"
        assert (entry["url"], entry["sha256"]) == (f"{files}/{file}", sha256(out / file)), name
        assert (entry["name"], entry["requires"]) == (manifest["workflow"]["name"], manifest["requires"]), name

    assert list(catalogs["steps"]["steps"]) == [STEP]
    step = catalogs["steps"]["steps"][STEP]
    assert (step["step_yml_url"], step["init_url"]) == (f"{files}/step-{STEP}-{version}-step.yml", f"{files}/step-{STEP}-{version}-init.py")
    # Spec Kit looks the checksums up under the names it stores the two files by, not under the names they are attached by.
    assert step["sha256"] == {"step.yml": sha256(out / f"step-{STEP}-{version}-step.yml"),
                              "__init__.py": sha256(out / f"step-{STEP}-{version}-init.py")}

    assert list(catalogs["bundles"]["bundles"]) == sorted(BUNDLES)
    for name, entry in catalogs["bundles"]["bundles"].items():
        manifest, file = load(ROOT / "bundles" / BUNDLES[name] / "bundle.yml"), f"bundle-{name}-{version}.zip"
        assert (entry["download_url"], entry["sha256"]) == (f"{files}/{file}", sha256(out / file)), name
        assert entry["provides"] == {kind: len(manifest["provides"][kind]) for kind in ("extensions", "presets", "steps", "workflows")}, name
        assert entry["requires"] == {"speckit_version": manifest["requires"]["speckit_version"]}, name
        assert (entry["name"], entry["role"], entry["description"]) == tuple(manifest["bundle"][field] for field in ("name", "role", "description")), name

    # With --base, another address stands where the repository's stood, in the files' addresses and in the catalogs' own.
    elsewhere = "https://127.0.0.1:8443/someone/a-stand-in"
    other = catalogs_of(build(ROOT, tmp_path / "elsewhere", "--base", elsewhere + "/"))
    for kind in KINDS:
        assert json.dumps(other[kind]) == json.dumps(catalogs[kind]).replace(f"{REPOSITORY}/releases/", f"{elsewhere}/releases/"), kind
        assert f"{elsewhere}/releases/latest/download/{kind}.json" in json.dumps(other[kind])
    done = run([sys.executable, BUILD, "--out", tmp_path / "plain", "--base", "http://127.0.0.1:8080/someone/a-stand-in"], ROOT)
    assert done.returncode == 2 and not (tmp_path / "plain").exists(), said(done)   # Spec Kit reads a catalog from an https address alone


# ── REL-11: installed by name, through the real Spec Kit, from a stand-in for GitHub ─

def openssl_program():
    """openssl, and on Windows the one that comes with Git where the path has none."""
    found = shutil.which("openssl")
    if not found and os.name == "nt" and shutil.which("git"):
        for folder in Path(shutil.which("git")).resolve().parents[:3]:
            for rel in ("usr/bin/openssl.exe", "mingw64/bin/openssl.exe"):
                if (folder / rel).is_file():
                    return str(folder / rel)
    return found


OPENSSL = openssl_program()
needs_the_stand_in = pytest.mark.skipif(shutil.which("specify") is None or OPENSSL is None,
                                        reason="installing by name needs Spec Kit's `specify` program, and `openssl` for the stand-in's certificate")


@pytest.fixture(scope="module")
def certificate(tmp_path_factory) -> tuple[Path, Path]:
    """A certificate for 127.0.0.1 and its key, made for this run and for nothing else."""
    folder = tmp_path_factory.mktemp("tls")
    (folder / "openssl.cnf").write_text(
        "[req]\ndistinguished_name = name\nx509_extensions = for_the_stand_in\nprompt = no\n[name]\nCN = 127.0.0.1\n"
        "[for_the_stand_in]\nsubjectAltName = IP:127.0.0.1\nbasicConstraints = critical, CA:TRUE\n"
        "subjectKeyIdentifier = hash\nauthorityKeyIdentifier = keyid:always\n", encoding="utf-8", newline="\n")
    done = run([OPENSSL, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-config", folder / "openssl.cnf",
                "-keyout", folder / "key.pem", "-out", folder / "cert.pem"], folder)
    if done.returncode != 0 or not (folder / "cert.pem").is_file():
        pytest.skip(f"openssl made no certificate for the stand-in: {said(done)}")
    return folder / "cert.pem", folder / "key.pem"


class Host:
    """GitHub's release host, stood in for on this machine.

    `web` answers as github.com does. It sends <repository>/releases/latest/download/<file> on to the newest release's
    <repository>/releases/download/<tag>/<file>, and that on to `files`, a second server, at an address that does not
    name the file and carries a query: as GitHub sends a download on to the host that stores it. There the file comes
    as application/octet-stream. Everything else is not found.

    `refuse` names files whose address on `web` is refused, and how many more times: with status 403 and the words that
    GitHub's API gave two jobs of the release check on 2026-12-13, when it had answered their addresses as often as it
    does in an hour without a sign-in (REL-24)."""
    REPOSITORY = "/imatiqul/agentic-spec-kit"
    LIMIT = "rate limit exceeded"

    def __init__(self, cert: Path, key: Path):
        self.releases: dict[str, Path] = {}      # tag: the folder that release was built into
        self.latest = None
        self.stored: list[tuple[str, str]] = []  # what each address on `files` gives: (tag, file)
        self.asked: list[str] = []               # every path asked for, in order
        self.refuse: dict[str, int] = {}         # a file's name: how many more times its address is refused
        self.lock = threading.Lock()
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(cert), str(key))
        host = self

        class Answer(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                host.answer(self)

            def log_message(self, *args):
                pass

        self.servers = []
        for _ in range(2):
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)
            server.daemon_threads = True
            server.socket = context.wrap_socket(server.socket, server_side=True)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.servers.append(server)
        self.web, self.files = (f"https://127.0.0.1:{server.server_address[1]}" for server in self.servers)
        self.base = self.web + self.REPOSITORY

    def publish(self, tag: str, folder: Path) -> None:
        self.releases[tag], self.latest = folder, tag

    def stop(self) -> None:
        for server in self.servers:
            server.shutdown()
            server.server_close()

    @staticmethod
    def send_on(request, address: str) -> None:
        request.send_response(302)
        request.send_header("Location", address)
        request.send_header("Content-Length", "0")
        request.end_headers()

    def answer(self, request) -> None:
        path = request.path.partition("?")[0]
        words = path.split("/")
        on_web = request.server is self.servers[0]
        with self.lock:
            self.asked.append(request.path)
            if on_web and path.startswith(f"{self.REPOSITORY}/releases/latest/download/") and len(words) == 7 and self.latest:
                return self.send_on(request, f"{self.base}/releases/download/{self.latest}/{words[6]}")
            if on_web and path.startswith(f"{self.REPOSITORY}/releases/download/") and len(words) == 7 and self.refuse.get(words[6], 0) > 0:
                self.refuse[words[6]] -= 1
                request.send_response(403, self.LIMIT)
                request.send_header("Content-Length", "0")
                request.end_headers()
                return None
            if on_web and path.startswith(f"{self.REPOSITORY}/releases/download/") and len(words) == 7 \
                    and words[5] in self.releases and (self.releases[words[5]] / words[6]).is_file():
                self.stored.append((words[5], words[6]))
                return self.send_on(request, f"{self.files}/github-production-release-asset/1/{len(self.stored) - 1}"
                                             f"?sp=r&rscd=attachment%3B+filename%3D{words[6]}&rsct=application%2Foctet-stream")
            if not on_web and path.startswith("/github-production-release-asset/1/") and words[-1].isdigit() and int(words[-1]) < len(self.stored):
                tag, name = self.stored[int(words[-1])]
                data = (self.releases[tag] / name).read_bytes()
                request.send_response(200)
                request.send_header("Content-Type", "application/octet-stream")
                request.send_header("Content-Disposition", f"attachment; filename={name}")
                request.send_header("Content-Length", str(len(data)))
                request.end_headers()
                request.wfile.write(data)
                return None
        return request.send_error(404)


def reaching_the_stand_in_alone(cert: Path, tmp: Path) -> dict:
    """The environment of a `specify` that trusts the stand-in's certificate and can reach no other address."""
    env = {name: value for name, value in os.environ.items() if not name.upper().startswith("SPECKIT_") and not name.upper().endswith("_PROXY")}
    nowhere = "http://127.0.0.1:9"   # the discard port: nothing listens there
    env.update(HTTPS_PROXY=nowhere, HTTP_PROXY=nowhere, ALL_PROXY=nowhere, NO_PROXY="127.0.0.1", SSL_CERT_FILE=str(cert), COLUMNS="200",
               GH_CONFIG_DIR=str(tmp / "no-gh-sign-in"), GH_TOKEN="", GITHUB_TOKEN="")
    if os.name != "nt":   # there a variable's name is the same in either case
        env.update(https_proxy=nowhere, http_proxy=nowhere, all_proxy=nowhere, no_proxy="127.0.0.1")
    return env


def by_name_lines() -> list[list[str]]:
    """The `specify` lines of the install guide's section on installing by name, word for word."""
    section = re.search(r"^### Install by name\n(.*?)(?=^#{2,3} )", read("docs/install.md"), re.S | re.M)
    assert section, "docs/install.md has no section on installing by name"
    return [shlex.split(line.split("  #")[0]) for line in section.group(1).splitlines() if line.startswith("specify ")]


def a_new_project(tmp: Path, env: dict, integration: str = "claude") -> Path:
    """A new Spec Kit project, with nothing of the kit in it, set up for one coding agent."""
    tmp.mkdir(parents=True, exist_ok=True)
    done = run(["specify", "init", "shop", "--integration", integration, "--non-interactive", "--ignore-agent-tools"], tmp, env)
    assert done.returncode == 0, said(done)
    return tmp / "shop"


def add_the_catalogs(project: Path, host: Host, env: dict) -> Path:
    """The five catalogs added with the lines the install guide gives, the stand-in in GitHub's place."""
    added = [line for line in by_name_lines() if "catalog" in line and "add" in line]
    assert len(added) == 5, added
    for line in added:
        assert sum(1 for word in line if word.startswith(f"{REPOSITORY}/releases/latest/download/")) == 1, line
        done = run([word.replace(REPOSITORY, host.base) for word in line], project, env)
        assert done.returncode == 0, (line, said(done))
    return project


def a_project_with_the_catalogs(tmp: Path, host: Host, env: dict) -> Path:
    """A new Spec Kit project that added the five catalogs with the lines the install guide gives, the stand-in in GitHub's place."""
    return add_the_catalogs(a_new_project(tmp, env), host, env)


def is_the_kits_workflow(installed: bytes, kits: bytes, on_windows: bool = os.name == "nt") -> bool:
    """Whether a workflow's file that Spec Kit installed from a catalog is the kit's (REL-15).

    The kit's bytes, on every system. On Windows also the same bytes with each line end written as CR LF: where the project
    has no file of that workflow yet, Spec Kit writes it through a file it does not open as binary, and Windows then writes
    it as text. A workflow from a folder, an extension, a preset and the step's two files are written as bytes on every system."""
    return installed == kits or (on_windows and installed == kits.replace(b"\n", b"\r\n"))


def how_it_differs(installed: bytes, kits: bytes) -> str:
    """What to say of a file that is not the kit's, where nobody can open it: a run on GitHub leaves its log and no file."""
    lines, the_kits = installed.replace(b"\r\n", b"\n").split(b"\n"), kits.split(b"\n")
    first = next((at for at, (one, other) in enumerate(zip(lines, the_kits), 1) if one != other), min(len(lines), len(the_kits)) + 1)
    cr_lf, ends = installed.count(b"\r\n"), installed.count(b"\n")   # counted here: Python 3.10 takes no backslash inside the braces of an f-string
    return (f"{len(installed)} bytes, the kit's has {len(kits)}; {cr_lf} of its {ends} line ends are CR LF; "
            + ("the lines are the kit's" if lines == the_kits else f"line {first} is the first that is not the kit's"))


def not_as_the_kit_has_it(project: Path, profile: str, kit: Path = ROOT, on_windows: bool = os.name == "nt") -> dict[str, str]:
    """Where what is installed in `project` differs from the parts of `profile` in `kit`, and how: a file missing, added or changed.
    Every file is held to the kit's bytes; a workflow's file is held as `is_the_kits_workflow` holds it."""
    pairs = [*((f".specify/extensions/{name}", f"extensions/{name}") for name in before.EXTENSIONS[profile]),
             (f".specify/presets/agentic-{profile}", f"presets/agentic-{profile}"),
             *((f".specify/workflows/{name}", f"workflows/{name}") for name in before.WORKFLOWS),
             *((f".specify/workflows/steps/{STEP}/{file}", f"steps/{STEP}/{file}") for file in ("step.yml", "__init__.py"))]
    differ = {}
    for installed, part in pairs:
        there, here = ({"": path} if path.is_file() else files_of(path) for path in (project / installed, kit / part))   # one of the step's two files, or a part's folder
        for rel in sorted(set(there) | set(here)):
            name = f"{installed}/{rel}".rstrip("/")
            if rel not in there or rel not in here:
                differ[name] = "not installed" if rel in here else "no file of the kit's"
                continue
            is_installed, kits = there[rel].read_bytes(), here[rel].read_bytes()
            if not (is_the_kits_workflow(is_installed, kits, on_windows) if part.startswith("workflows/") else is_installed == kits):
                differ[name] = how_it_differs(is_installed, kits)
    return differ


@pytest.fixture(scope="module")
def host(certificate):
    """The stand-in, for the tests that publish one release there and leave it."""
    stand_in = Host(*certificate)
    try:
        yield stand_in
    finally:
        stand_in.stop()


def published(host: Host, kit: Path, out: Path) -> str:
    """A release of `kit` built for the stand-in and published there as the newest; its version."""
    version = kit_version(kit)
    host.publish(f"v{version}", out if out.is_dir() else build(kit, out, "--base", host.base))
    return version


@needs_the_stand_in
def test_AC_005_the_lite_bundle_installs_by_name_file_for_file_and_the_newcomers_walk_passes_there(host, certificate, workshop, tmp_path):
    version = published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    project = a_project_with_the_catalogs(tmp_path / "lite", host, env)
    assert ["specify", "bundle", "install", "agentic-lite"] in by_name_lines(), "the guide's own line"
    done = run(["specify", "bundle", "install", "agentic-lite"], project, env)
    assert done.returncode == 0, said(done)
    assert not not_as_the_kit_has_it(project, "lite")
    for name in set(before.EXTENSIONS["standard"]) - set(before.EXTENSIONS["lite"]):
        assert not (project / ".specify" / "extensions" / name).exists(), f"{name} is no part of Lite"

    # The whole way GitHub sends a download: the newest release's address, that release's, and the host that stores files.
    assert f"{host.REPOSITORY}/releases/latest/download/bundles.json" in host.asked
    assert f"{host.REPOSITORY}/releases/download/v{version}/extension-agentic-{version}.zip" in host.asked
    assert sum(1 for path in host.asked if path.startswith("/github-production-release-asset/")) >= 7 + 5, "seven parts and five catalogs"

    def kit(*words):
        return run([sys.executable, walk.KIT, *words], project, env)

    done = kit("--version")
    assert done.returncode == 0 and done.stdout.strip() == f"agentic-spec-kit {version}", said(done)
    given = {"project": project, "kit": kit}
    steps = [step for name, step in vars(walk).items() if name.startswith("test_") and callable(step)]
    assert len(steps) >= 5, "the newcomer's walk, as tests/test_install_walk.py has it"
    for step in steps:
        step(**{name: given[name] for name in inspect.signature(step).parameters})


@needs_the_stand_in
def test_AC_005_the_standard_and_regulated_bundles_and_the_mcp_extension_install_by_name(host, certificate, workshop, tmp_path):
    version = published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    for profile, extensions in (("standard", 6), ("regulated", 7)):
        project = a_project_with_the_catalogs(tmp_path / profile, host, env)
        done = run(["specify", "bundle", "install", f"agentic-{profile}"], project, env)
        assert done.returncode == 0, (profile, said(done))
        assert len(before.EXTENSIONS[profile]) == extensions and not not_as_the_kit_has_it(project, profile), profile
        assert (project / ".specify" / "extensions" / "agentic-hipaa").exists() == (profile == "regulated"), "the HIPAA pack comes with Regulated alone"

    assert not (project / ".specify" / "extensions" / "agentic-mcp").exists(), "no bundle brings the MCP server"
    assert ["specify", "extension", "add", "agentic-mcp"] in by_name_lines(), "the guide's own line"
    done = run(["specify", "extension", "add", "agentic-mcp"], project, env)
    assert done.returncode == 0, said(done)
    there, here = files_of(project / ".specify" / "extensions" / "agentic-mcp"), files_of(ROOT / "extensions" / "agentic-mcp")
    assert sorted(there) == sorted(here) and all(there[rel].read_bytes() == here[rel].read_bytes() for rel in here)
    assert f"{host.REPOSITORY}/releases/download/v{version}/extension-agentic-mcp-{version}.zip" in host.asked


@needs_the_stand_in
def test_AC_006_a_newer_release_reaches_a_project_with_bundle_update_once_its_copies_of_the_catalogs_are_gone(certificate, tmp_path):
    host = Host(*certificate)   # a host of its own: its newest release changes under the project
    try:
        version = published(host, ROOT, tmp_path / "first")
        env = reaching_the_stand_in_alone(certificate[0], tmp_path)
        project = a_project_with_the_catalogs(tmp_path / "project", host, env)
        done = run(["specify", "bundle", "install", "agentic-lite"], project, env)
        assert done.returncode == 0, said(done)

        newer = kit_version().rsplit(".", 1)[0] + f".{int(kit_version().rsplit('.', 1)[1]) + 1}"
        kit = copy_of_the_kit(tmp_path)
        done = run([sys.executable, kit / "scripts" / "set_version.py", newer], kit)
        assert done.returncode == 0, said(done)
        assert published(host, kit, tmp_path / "second") == newer and host.latest == f"v{newer}"

        done = run(["specify", "bundle", "update", "agentic-lite"], project, env)
        told = " ".join((done.stdout + done.stderr).split())
        assert done.returncode == 1 and newer in told and version in told, said(done)   # the version the bundle pins, and the one the remembered catalog has
        assert not not_as_the_kit_has_it(project, "lite"), "what is installed is still the first release"

        for cache in CACHES:
            assert (project / cache).is_dir(), f"Spec Kit keeps no {cache}: where does it keep that catalog now?"
            shutil.rmtree(project / cache)
        done = run(["specify", "bundle", "update", "agentic-lite"], project, env)
        assert done.returncode == 0, said(done)
        done = run([sys.executable, walk.KIT, "--version"], project, env)
        assert done.returncode == 0 and done.stdout.strip() == f"agentic-spec-kit {newer}", said(done)
        assert not not_as_the_kit_has_it(project, "lite", kit), "every part is the newer release's, file for file"
    finally:
        host.stop()


@needs_the_stand_in
def test_AC_010_a_file_that_is_not_what_its_catalog_says_is_refused_whatever_its_kind(certificate, tmp_path):
    host = Host(*certificate)   # a host of its own: its files change under the project
    try:
        version = published(host, ROOT, tmp_path / "release")
        env = reaching_the_stand_in_alone(certificate[0], tmp_path)
        project = a_project_with_the_catalogs(tmp_path / "project", host, env)
        parts = [".specify/extensions/agentic", ".specify/extensions/agentic-team", ".specify/presets/agentic-lite",
                 f".specify/workflows/steps/{STEP}", *(f".specify/workflows/{name}" for name in WORKFLOWS)]
        for kind, name in (("an extension's archive", f"extension-agentic-team-{version}.zip"), ("a preset's archive", f"preset-agentic-lite-{version}.zip"),
                           ("a workflow's file", f"workflow-agentic-sdd-team-{version}.yml"), ("one of the step's two files", f"step-{STEP}-{version}-init.py"),
                           ("a bundle's archive", f"bundle-agentic-lite-{version}.zip")):
            file = tmp_path / "release" / name
            as_built = file.read_bytes()
            if name.endswith(".zip"):   # the same archive with one file more: a zip any reader takes, and not the bytes the catalog knows
                with zipfile.ZipFile(file) as packed:
                    entries = [(info.filename, packed.read(info)) for info in packed.infolist()]
                file.write_bytes(stored_zip(sorted([*entries, ("zz-added-after-the-build.md", b"no part of the kit\n")])))
            else:
                file.write_bytes(as_built + b"\n# one line more than the catalog knows of\n")
            done = run(["specify", "bundle", "install", "agentic-lite"], project, env)
            file.write_bytes(as_built)
            assert done.returncode == 1, (kind, said(done))
            assert [part for part in parts if (project / part).exists()] == [], f"{kind} was changed, and a part of the bundle stayed installed"
        done = run(["specify", "bundle", "install", "agentic-lite"], project, env)
        assert done.returncode == 0 and not not_as_the_kit_has_it(project, "lite"), said(done)   # as built, the same project takes it
    finally:
        host.stop()


# ── REL-15: what Spec Kit writes on Windows ─────────────────────────────────────────

def test_AC_011_an_installed_workflow_is_the_kits_bytes_or_on_windows_the_same_lines_with_cr_lf(tmp_path):
    for name in WORKFLOWS:
        kits = (ROOT / "workflows" / name / "workflow.yml").read_bytes()
        assert b"\r" not in kits and kits.count(b"\n") > 10, f"{name}: the kit has it with LF line ends"
        as_windows_writes_text = kits.replace(b"\n", b"\r\n")
        for on_windows in (False, True):
            assert is_the_kits_workflow(kits, kits, on_windows), "the same bytes, on any system"
            assert is_the_kits_workflow(as_windows_writes_text, kits, on_windows) is on_windows, "CR LF line ends: on Windows, and nowhere else"
            assert b"workflow" in kits
            for what, other in (("one line end alone is CR LF", kits.replace(b"\n", b"\r\n", 1)),
                                ("one line end alone is LF", as_windows_writes_text.replace(b"\r\n", b"\n", 1)),
                                ("a line is added", kits + b"# one line more\n"),
                                ("a line is added, with CR LF", as_windows_writes_text + b"# one line more\r\n"),
                                ("the last line end is missing", kits[:-1]),
                                ("the last line end is missing, with CR LF", as_windows_writes_text[:-2]),
                                ("a line ends in CR CR LF", as_windows_writes_text.replace(b"\r\n", b"\r\r\n", 1)),
                                ("every line ends in CR CR LF", as_windows_writes_text.replace(b"\n", b"\r\n")),
                                ("every line ends in CR alone", kits.replace(b"\n", b"\r")),
                                ("a letter is changed", kits.replace(b"workflow", b"workfl0w", 1)),
                                ("a letter is changed, with CR LF", as_windows_writes_text.replace(b"workflow", b"workfl0w", 1)),
                                ("the file is empty", b"")):
                assert other not in (kits, as_windows_writes_text) and not is_the_kits_workflow(other, kits, on_windows), f"{name}: {what}"
    assert is_the_kits_workflow.__defaults__ == not_as_the_kit_has_it.__defaults__[-1:] == (os.name == "nt",), "by default, the system the test runs on"

    # What a test says of a file that is not the kit's: both sizes, its line ends, and the first line that is not the kit's.
    kits = b"one\ntwo\nthree\n"
    assert how_it_differs(b"one\r\ntwo\r\nthree\r\n", kits) == "17 bytes, the kit's has 14; 3 of its 3 line ends are CR LF; the lines are the kit's"
    assert how_it_differs(b"one\r\ntwo\nthree\n", kits) == "15 bytes, the kit's has 14; 1 of its 3 line ends are CR LF; the lines are the kit's"
    assert how_it_differs(b"one\ntwo\nthr3e\n", kits) == "14 bytes, the kit's has 14; 0 of its 3 line ends are CR LF; line 3 is the first that is not the kit's"
    assert how_it_differs(b"one\r\ntw0\r\nthr3e\r\n", kits) == "17 bytes, the kit's has 14; 3 of its 3 line ends are CR LF; line 2 is the first that is not the kit's"
    assert how_it_differs(b"one\ntwo\nthree\nfour\n", kits) == "19 bytes, the kit's has 14; 0 of its 4 line ends are CR LF; line 4 is the first that is not the kit's"
    assert how_it_differs(b"one\ntwo\nthree", kits) == "13 bytes, the kit's has 14; 0 of its 2 line ends are CR LF; line 4 is the first that is not the kit's"
    assert how_it_differs(b"one\r\r\ntwo\nthree\n", kits) == "16 bytes, the kit's has 14; 1 of its 3 line ends are CR LF; line 1 is the first that is not the kit's"
    assert how_it_differs(b"", kits) == "0 bytes, the kit's has 14; 0 of its 0 line ends are CR LF; line 1 is the first that is not the kit's"

    # Only a workflow is held this way. A folder laid out as a project with the Lite parts in it, each file the kit's bytes:
    project, compiled = tmp_path / "project", shutil.ignore_patterns("__pycache__", "*.pyc")
    for name in before.EXTENSIONS["lite"]:
        shutil.copytree(ROOT / "extensions" / name, project / ".specify" / "extensions" / name, ignore=compiled)
    shutil.copytree(ROOT / "presets" / "agentic-lite", project / ".specify" / "presets" / "agentic-lite", ignore=compiled)
    shutil.copytree(ROOT / "steps" / STEP, project / ".specify" / "workflows" / "steps" / STEP, ignore=compiled)
    for name in WORKFLOWS:
        shutil.copytree(ROOT / "workflows" / name, project / ".specify" / "workflows" / name, ignore=compiled)
    assert not_as_the_kit_has_it(project, "lite", on_windows=False) == {} == not_as_the_kit_has_it(project, "lite", on_windows=True)

    def with_cr_lf(rel: str) -> str:
        kits = (project / rel).read_bytes()
        (project / rel).write_bytes(kits.replace(b"\n", b"\r\n"))
        ends = kits.count(b"\n")
        assert ends > 2 and b"\r" not in kits, rel
        return f"{len(kits) + ends} bytes, the kit's has {len(kits)}; {ends} of its {ends} line ends are CR LF; the lines are the kit's"

    workflow = ".specify/workflows/agentic-sdd-team/workflow.yml"
    said_of_it = with_cr_lf(workflow)
    assert not_as_the_kit_has_it(project, "lite", on_windows=True) == {}
    assert not_as_the_kit_has_it(project, "lite", on_windows=False) == {workflow: said_of_it}
    changed = {}
    for rel in (".specify/extensions/agentic/extension.yml", ".specify/extensions/agentic-team/scripts/agentic_kit_team/__init__.py",
                ".specify/presets/agentic-lite/preset.yml", f".specify/workflows/steps/{STEP}/step.yml", f".specify/workflows/steps/{STEP}/__init__.py"):
        changed[rel] = with_cr_lf(rel)
        assert not_as_the_kit_has_it(project, "lite", on_windows=True) == changed, f"{rel}: no file but a workflow's may have other line ends"
    assert not_as_the_kit_has_it(project, "lite", on_windows=False) == {**changed, workflow: said_of_it}

    # A file that is missing, and one that the kit does not have, are named with which of the two they are.
    (project / ".specify/extensions/agentic-team/extension.yml").unlink()
    (project / ".specify/workflows/agentic-sdd/left-behind.tmp").write_bytes(b"no file of the kit's\n")
    (project / f".specify/workflows/steps/{STEP}/step.yml").unlink()
    found = not_as_the_kit_has_it(project, "lite", on_windows=True)
    assert found == {**{rel: said for rel, said in changed.items() if not rel.endswith("/step.yml")}, ".specify/extensions/agentic-team/extension.yml": "not installed",
                     ".specify/workflows/agentic-sdd/left-behind.tmp": "no file of the kit's", f".specify/workflows/steps/{STEP}/step.yml": "not installed"}

    for rel in ("docs/limits.md", "docs/install.md", *(f"bundles/{folder}/README.md" for folder in BUNDLES.values())):
        text = " ".join(read(rel).split())
        assert "with Windows line ends" in text and "workflow" in text, f"{rel} does not say what Spec Kit writes on Windows"


# ── REL-16: what the second run on GitHub showed ────────────────────────────────────

def test_AC_012_the_documents_say_what_the_second_run_showed_and_what_is_still_not_known():
    def section(rel: str, heading: str) -> str:
        found = re.search(rf"^{re.escape(heading)}[^\n]*\n(.*?)(?=^#{{2,3}} |\Z)", read(rel), re.S | re.M)
        assert found, f"{rel} has no section {heading}"
        return found.group(1)

    by_name = section("docs/limits.md", "## A release that installs by name")
    limits, guide = " ".join(by_name.split()), " ".join(section("docs/install.md", "### Install by name").split())
    for rel, text, says in (("docs/limits.md", limits, "On Windows the tests that install by name passed on 2026-12-08"),
                            ("docs/install.md", guide, "it passed on Windows with Spec Kit 1.4.3")):
        assert says in text and "2026-12-08" in text, f"{rel} does not say that the tests that install by name passed on Windows, and when"
        for gone in ("did not pass", "that has not run", "have not run on Windows", "stopped where it compares"):
            assert gone not in text, f"{rel} still says of installing by name: {gone}"

    # Each point of the limits is one line. What ran on Windows is held in the point that says so, and not in the one about Linux.
    points = [line for line in by_name.splitlines() if line.startswith("- **On Windows")]
    assert len(points) == 2, "docs/limits.md has two points on Windows and installing by name: what ran there, and what Spec Kit writes there"
    ran, writes = points
    for point, says in ((ran, ("On Windows the tests that install by name passed on 2026-12-08", "the Lite, Standard and Regulated bundles installed by name",
                               "the newcomer's walk passed in a project installed that way", "the MCP extension installed by name", "a project moved to a newer release",
                               "a changed file of each kind was refused", "no person has installed by name on a machine of their own", "Nothing of it ran on macOS")),
                        (writes, ("with Windows line ends", "the second run on Windows bore it out", "no workflow was run on Windows in a project installed by name",
                                  "nobody has told upstream"))):
        for words in says:
            assert words in point, f"docs/limits.md does not say, in the point that starts {point[:60]!r}: {words}"


# ── REL-12: the release workflow ────────────────────────────────────────────────────

def test_AC_007_the_release_workflow_runs_on_a_tag_alone_and_only_a_job_that_runs_no_test_can_write():
    assert RELEASE.is_file(), "there is no .github/workflows/release.yml"
    text, workflow = RELEASE.read_text(encoding="utf-8"), load(RELEASE)
    on = workflow.get("on", workflow.get(True))   # YAML reads a bare `on` as the truth value
    assert on == {"push": {"tags": ["v*"]}}, on
    assert workflow["permissions"] == {"contents": "read"}
    assert list(workflow["jobs"]) == ["tested", "draft"]
    tested, draft = workflow["jobs"]["tested"], workflow["jobs"]["draft"]
    assert "permissions" not in tested, "the job that runs the tests and Spec Kit can do what the workflow can: read"
    assert draft["permissions"] == {"contents": "write"} and draft["needs"] == "tested"
    assert len(re.findall(r"^\s*[a-z-]+:\s*write\b", text, re.M)) == 1, "and no other write permission anywhere in the file"

    pinned = {step["uses"] for other in load(WORKFLOWS_OF_THE_PIPELINE / "tests.yml")["jobs"].values() for step in other["steps"] if "uses" in step}
    for name, job in workflow["jobs"].items():
        assert job["runs-on"] == "ubuntu-24.04" and isinstance(job.get("timeout-minutes"), int), name
        uses = [step["uses"] for step in job["steps"] if "uses" in step]
        assert uses and set(uses) <= pinned, f"{name}: every action is one tests.yml uses, at the same commit"
        assert all(len(action.split("@")[1]) == 40 for action in uses), f"{name}: and each is named by a commit"
        checkout = next(step for step in job["steps"] if "actions/checkout@" in str(step.get("uses")))
        # No credential stays in a checkout. The job that tests has the history, to look for the commit on main.
        assert checkout["with"] == ({"persist-credentials": False, "fetch-depth": 0} if name == "tested" else {"persist-credentials": False}), name
        assert all("${{" not in str(step.get("run", "")) for step in job["steps"]), f"{name}: a value reaches a command through the environment, never pasted into it"

    assert "secrets." not in text and "pull_request" not in text and "workflow_dispatch" not in text and "schedule" not in text
    assert text.count("github.token") == 1, "the token is named once"
    assert not re.search(r"gh release (edit|upload|delete)|--draft=false|--latest\b", text), "nothing publishes the draft"

    def at(runs: list[str], pattern: str) -> int:
        found = [index for index, script in enumerate(runs) if re.search(pattern, script)]
        assert len(found) == 1, f"one step with `{pattern}`: {found}"
        return found[0]

    # The job that can write: PyYAML alone, no test, the files that were tested or none, and the token for its last step.
    steps = draft["steps"]
    runs = [str(step.get("run", "")) for step in steps]
    assert [step for step in [*tested["steps"], *steps] if "github.token" in json.dumps(step)] == [steps[-1]], "the token goes to the last step alone"
    assert steps[-1]["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert re.search(r"\bgh release create\b[^\n]*--draft\b", runs[-1]) and "--verify-tag" in runs[-1], runs[-1]
    assert [script for script in runs if "pip install" in script] == ['python -m pip install "pyyaml==6.0.3"']
    assert not any(word in script for script in runs for word in ("pytest", "specify", "agentic.py")), "no test and no Spec Kit where the token is"
    again = at(runs, r"scripts/build_release\.py --out")
    assert again < len(steps) - 1 and steps[again]["env"] == {"TESTED": "${{ needs.tested.outputs.sums }}"}
    assert re.search(r'if \[ -z "\$TESTED" \] \|\| \[ "\$built" != "\$TESTED" \]; then\n.*\n\s*exit 1\n', runs[again]), runs[again]
    sums = "sha256sum dist/SHA256SUMS | cut -d ' ' -f 1"
    assert f'built="$({sums})"' in runs[again]

    # The job that tests: the tag and the commit are looked at before anything is built, and a skipped test stops it.
    steps = tested["steps"]
    runs = [str(step.get("run", "")) for step in steps]
    tag, on_main, tests, built_at = (at(runs, r"agentic\.py --version"), at(runs, r"git merge-base --is-ancestor"),
                                     at(runs, r"pytest tests/test_release_by_name\.py"), at(runs, r"scripts/build_release\.py --out"))
    assert tag < built_at and on_main < built_at and tests < built_at
    assert "set_version.py --check" in runs[tag] and steps[tag]["env"] == {"TAG": "${{ github.ref_name }}"}, "the tag against the kit's one version"
    assert re.search(r'if ! git merge-base --is-ancestor "\$GITHUB_SHA" refs/remotes/origin/main; then\n.*\n\s*exit 1\n', runs[on_main]), runs[on_main]
    assert "skipped" in runs[tests], "a test of the release that was skipped stops the job"
    assert "| tee" in runs[tests] and steps[tests].get("shell") == "bash", "named, the shell fails the step when the tests before the pipe fail"
    assert tested["outputs"] == {"sums": "${{ steps.build.outputs.sums }}"} and steps[built_at].get("id") == "build"
    assert f'echo "sums=$({sums})" >> "$GITHUB_OUTPUT"' in runs[built_at], "the same checksum, taken the same way in both jobs"


def as_github_runs_it(step: dict, cwd: Path, env: dict, values: dict):
    """One step's script, run here as GitHub runs it: with bash, stopping at the first command that fails, and through a
    pipe as well where the step names its shell. What the step takes from GitHub comes through its environment."""
    script = cwd.parent / "step.sh"
    script.write_text(step["run"], encoding="utf-8", newline="\n")
    given = {name: values[str(value)] for name, value in (step.get("env") or {}).items()}
    how = ["--noprofile", "--norc", "-eo", "pipefail"] if step.get("shell") == "bash" else ["-e"]
    return run([walk.bash_program(), *how, script], cwd, {**env, **given})


@pytest.mark.skipif(os.name == "nt" or shutil.which("git") is None or shutil.which("sha256sum") is None or walk.bash_program() is None,
                    reason="the steps of the release workflow are written for a Linux runner: bash, git and sha256sum")
def test_AC_007_run_here_the_steps_stop_where_they_should_and_else_call_for_one_draft_with_every_file(tmp_path):
    printed = subprocess.run([sys.executable, "-c", "print('a line')"], capture_output=True).stdout
    if printed != b"a line\n":   # a step compares what `agentic.py --version` prints, and bash keeps a carriage return
        pytest.skip("this Python ends a printed line with CR LF; the steps are written for a Linux runner, where it ends with LF")
    workflow = load(RELEASE)
    tested = {step.get("name"): step for step in workflow["jobs"]["tested"]["steps"]}
    draft = {step.get("name"): step for step in workflow["jobs"]["draft"]["steps"]}
    version = kit_version()

    # A clone as the runner has it: the kit's files, committed, and that commit on main.
    kit = copy_of_the_kit(tmp_path)
    git = ["git", "-c", "user.name=a test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]
    for words in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "the kit"], ["update-ref", "refs/remotes/origin/main", "HEAD"]):
        done = run([*git, *words], kit)
        assert done.returncode == 0, said(done)
    commit = run(["git", "rev-parse", "HEAD"], kit).stdout.strip()

    # `python` is this Python, except that a run of pytest says and ends as the test tells it to; `gh` writes down what it was called with.
    programs = tmp_path / "bin"
    programs.mkdir()
    (programs / "python").write_text(f'''#!/bin/sh
if [ "$1" = "-m" ] && [ "$2" = "pytest" ]; then echo "$PYTEST_SAYS"; exit "$PYTEST_ENDS"; fi
exec "{sys.executable}" "$@"
''', encoding="utf-8", newline="\n")
    (programs / "gh").write_text('''#!/bin/sh
for word in "$@"; do printf '%s\\n' "$word" >> "$CALLED_WITH"; done
''', encoding="utf-8", newline="\n")
    for program in programs.iterdir():
        program.chmod(0o755)
    called, handed_on = tmp_path / "gh-was-called-with.txt", tmp_path / "github-output.txt"
    env = {**os.environ, "PATH": f"{programs}{os.pathsep}{os.environ['PATH']}", "GITHUB_SHA": commit, "GITHUB_OUTPUT": str(handed_on),
           "CALLED_WITH": str(called), "PYTEST_SAYS": "15 passed in 30.00s", "PYTEST_ENDS": "0"}
    values = {"${{ github.ref_name }}": f"v{version}", "${{ github.repository }}": "imatiqul/agentic-spec-kit", "${{ github.token }}": "no token at all"}

    # The job that tests. The tag against the kit's version:
    step = tested["The tag is the kit's one version"]
    assert as_github_runs_it(step, kit, env, values).returncode == 0
    for other in ("v9.9.9", version, f"v{version}-rc1", f"release-{version}"):
        done = as_github_runs_it(step, kit, env, {**values, "${{ github.ref_name }}": other})
        assert done.returncode == 1 and "::error::" in done.stdout, (other, said(done))
    # The commit against main: a commit that main does not have stops it.
    step = tested["The tagged commit is on main"]
    assert as_github_runs_it(step, kit, env, values).returncode == 0
    (kit / "not-on-main.txt").write_text("a commit that main does not have\n", encoding="utf-8")
    for words in (["add", "-A"], ["commit", "-q", "-m", "ahead of main"]):
        assert run([*git, *words], kit).returncode == 0
    ahead = run(["git", "rev-parse", "HEAD"], kit).stdout.strip()
    done = as_github_runs_it(step, kit, {**env, "GITHUB_SHA": ahead}, values)
    assert done.returncode == 1 and "::error::" in done.stdout, said(done)
    assert run(["git", "reset", "-q", "--hard", commit], kit).returncode == 0
    # The tests: they pass and none is skipped, or the step fails, through the pipe too.
    step = tested["The tests of the release, none of them skipped"]
    assert as_github_runs_it(step, kit, env, values).returncode == 0
    done = as_github_runs_it(step, kit, {**env, "PYTEST_SAYS": "12 passed, 3 skipped in 4.00s"}, values)
    assert done.returncode == 1 and "::error::" in done.stdout, said(done)
    done = as_github_runs_it(step, kit, {**env, "PYTEST_SAYS": "1 failed, 14 passed in 30.00s", "PYTEST_ENDS": "1"}, values)
    assert done.returncode != 0, "a failed test fails the step although `tee` after it ends well"
    # The build, and the checksum of the list of files handed on.
    done = as_github_runs_it(tested["Build the release, and hand on the checksum of its list of files"], kit, env, values)
    assert done.returncode == 0, said(done)
    sums = sha256(kit / "dist" / "SHA256SUMS")
    assert handed_on.read_text(encoding="utf-8") == f"sums={sums}\n"
    assert sorted(path.name for path in (kit / "dist").iterdir()) == release_files(version)

    # The job that writes, in a checkout of its own: the same files, or it stops before `gh` is called.
    shutil.rmtree(kit / "dist")
    step = draft["Build the release again, and stop unless it is the one that was tested"]
    for other in ("", "0" * 64):
        done = as_github_runs_it(step, kit, env, {**values, "${{ needs.tested.outputs.sums }}": other})
        assert done.returncode == 1 and "::error::" in done.stdout, (other, said(done))
        shutil.rmtree(kit / "dist")
    assert as_github_runs_it(step, kit, env, {**values, "${{ needs.tested.outputs.sums }}": sums}).returncode == 0
    assert not called.exists(), "nothing has called gh so far"
    done = as_github_runs_it(draft["Create the draft release, for a person to publish"], kit, env, values)
    assert done.returncode == 0, said(done)
    words = called.read_text(encoding="utf-8").splitlines()
    assert words[:7] == ["release", "create", f"v{version}", "--draft", "--verify-tag", "--title", f"agentic-spec-kit {version}"], words[:7]
    assert words[7] == "--notes" and f"https://github.com/imatiqul/agentic-spec-kit/blob/v{version}/docs/install.md#install-by-name" in words[8]
    assert not_the_release(words[9:], version) == [], "one call, with every file of the release, each once, and nothing else"


# ── REL-18: the documents say that a release is published, and what ran against GitHub ──

def test_AC_014_the_documents_say_that_a_release_is_published_and_what_ran_against_github():
    def flat(rel: str) -> str:
        return " ".join(read(rel).split())

    limits, guide, upgrade, places, notes = (flat(rel) for rel in ("docs/limits.md", "docs/install.md", "docs/upgrade.md", "docs/where-things-are.md",
                                                                     "docs/release-notes.md"))
    readme = flat("README.md")   # the table "Where things are" is a document of its own since 2026-12-16 (RBR-6)
    by_name = limits.split("## A release that installs by name")[1].split(" ## ")[0]
    for words in ("- **Release 0.7.0 is published since 2026-12-13.**", "the draft that the release job made was published that day at 04:20 UTC, at the owner's word",
                  "It holds 25 files", "each has the SHA-256 that `SHA256SUMS` lists",
                  "that list is the one a build of the tagged commit gives. Nothing is signed. Until 2026-12-16 it was the one release there was",
                  "the next point has release 0.7.1, and the first updates from one published release to the next.",
                  "- **The release job ran twice on 2026-12-13 and once on 2026-12-16, and passed each time.**", "Run 49059479847",
                  "run 49061437210 made the draft that was published",
                  "the 18 tests of the release passed with none skipped", "both jobs built the same 25 files",
                  "What has not run on GitHub is a step that stops the job", "are held by the rehearsal alone",
                  "- **Installing by name runs against a stand-in in the pipeline, and ran against GitHub itself on 2026-12-13: by hand on Linux, "
                  "and in the release check on Linux, Windows and macOS.**",
                  "the Lite bundle and the MCP extension with Spec Kit 1.5.0 and with 1.4.3, and the Standard and Regulated bundles with 1.5.0. Each installed",
                  "Each installed, file for file what the kit has at the tag",
                  "A log of the requests, taken later that day, shows the first way: Spec Kit asked GitHub's API twice for each archive and each workflow, "
                  "and took the step's two files and the catalogs from their own addresses.",
                  "The same evening the release check installed the three bundles from GitHub on Windows and on macOS as well; the point on the script, below, has that run.",
                  "An update was not tried against GitHub until 2026-12-16, when there was a second release: the point on release 0.7.1, above, has it."):
        assert words in by_name, f"docs/limits.md, on the release that installs by name, does not say: {words}"
    for words in ("- **Until 2026-12-13 no release was published, and the repository had no tag.** Release 0.7.0 is published since that day.",
                  "- **A bundle installs by its name from a release, and the first one, 0.7.0, is published since 2026-12-13.**"):
        assert words in limits, f"docs/limits.md does not say: {words}"

    assert ("Until 2026-12-13 none of it had run against GitHub, since no release was published. That day release 0.7.0 was, and the lines above installed the Lite "
            "bundle and the MCP extension, with Spec Kit 1.5.0 and with 1.4.3, and the Standard and Regulated bundles, with 1.5.0, from GitHub itself, on Linux: file "
            "for file what the kit has at the tag.") in guide, "docs/install.md does not say what ran against GitHub"
    assert "Release 0.7.0 is published since 2026-12-13, and release 0.7.1 since 2026-12-16." in upgrade, "docs/upgrade.md does not say that a release is published"
    assert ("Until 2026-12-13 no release was published, so the first way is the one that had been used; release 0.7.0 is published since that day") in upgrade, \
        "docs/upgrade.md, at its head, does not say that a release is published"
    assert "release 0.7.0 is published since 2026-12-13. |" in places and "The workflow first ran on 2026-12-13, twice, for release 0.7.0, and passed both times. |" in places
    assert '(`docs/install.md`, "Install by name"); release 0.7.0 is published since 2026-12-13.' in notes

    head = " ".join(line.lstrip("# ") for line in RELEASE.read_text(encoding="utf-8").split("\nname: release\n")[0].splitlines())
    for words in ("Run again for the same tag while its draft is still there, the workflow makes a second draft beside the first",
                  "Remove the first draft before the tag is pushed again", "The workflow first ran that day, twice, for the tag v0.7.0, and passed both times"):
        assert words in head, f"the head of release.yml does not say: {words}"

    # What was true until the release: no document says it of today.
    for rel, text in (("docs/limits.md", limits), ("docs/install.md", guide), ("docs/upgrade.md", upgrade), ("README.md", readme), (WHERE_THINGS_ARE, places),
                      ("the head of release.yml", head)):
        for gone in ("no release is published", "No release is published", "No release exists", "none is published", "The release job has not run",
                     "No part of it has run on GitHub", "the workflow has not run", "this workflow has not run", "the last step fails",
                     "ran against a stand-in, not against GitHub", "None of it has run against GitHub"):
            assert gone not in text, f"{rel} still says: {gone}"
    assert "as of 2026-12-07 no release is published" not in notes.split("## Installing")[1], "the release notes' paragraph on installing still says that no release is published"


# ── REL-13, REL-14: the documents ───────────────────────────────────────────────────

def test_AC_008_the_documents_say_how_to_install_and_update_by_name_and_what_has_not_run():
    guide = read("docs/install.md")
    section = re.search(r"^### Install by name\n(.*?)(?=^#{2,3} )", guide, re.S | re.M)
    assert section, "docs/install.md has no section on installing by name"
    by_name = section.group(1)
    for words in ("extension catalog add", "preset catalog add", "workflow catalog add", "workflow step catalog add", "bundle catalog add"):
        assert f"specify {words} {REPOSITORY}/releases/latest/download/" in by_name, words
    for words in ("specify bundle install agentic-lite", "specify extension add agentic-mcp", f"({REPOSITORY}/releases)",
                  "only that catalog", "docs/upgrade.md"):
        assert words in by_name, words

    upgrade = read("docs/upgrade.md")
    for words in ("specify bundle update", "an hour", *CACHES):
        assert words in upgrade, words

    limits = " ".join(read("docs/limits.md").split())
    for words in ("Release 0.7.0 is published since 2026-12-13", "Release 0.7.1 is published since 2026-12-16",
                  "The release job ran twice on 2026-12-13 and once on 2026-12-16", "Every part carries the kit's one version"):
        assert words in limits, words
    for gone in ("No bundle installs by its name", "Each part has a version of its own"):
        assert gone not in limits, gone

    for name, folder in BUNDLES.items():
        readme = read(f"bundles/{folder}/README.md")
        assert "does not work yet" not in readme and f"specify bundle install {name}" in readme, folder
        description = load(ROOT / "bundles" / folder / "bundle.yml")["bundle"]["description"]
        assert "install.sh" not in description and "script" not in description.lower(), f"{folder}: {description}"
        assert folder in description.lower() and "extensions" in description and "workflows" in description, f"{folder}: {description}"

    assert "docs/design/release-by-name.md" in read(WHERE_THINGS_ARE)


def test_AC_009_the_guide_leads_with_the_install_script_and_installing_by_name_follows():
    guide = read("docs/install.md")
    script, no_clone, by_name = (guide.index(heading) for heading in ("\n## 1. Install into a Spec Kit project\n", "\n### Install without a clone\n",
                                                                     "\n### Install by name\n"))
    assert script < no_clone < by_name < guide.index("\n## 2. Configure\n")


# ── REL-19, REL-20: the kit taken out of a project again ────────────────────────────

WHERE_THINGS_ARE = "docs/where-things-are.md"   # the README's table "Where things are", since 2026-12-16 (RBR-6)
REMOVE = "docs/remove.md"
GUARD = "speckit.agentic-team.guard"   # the command that the agent team asks the coding agent's runtime to run before each tool call
OFF, ON = ["specify", "extension", "disable", "agentic-team"], ["specify", "extension", "enable", "agentic-team"]
ROLES = ".specify/agentic/roles.yml"   # a file that only people and kit commands write: the guard stops a file tool's write to it
NO_SIGN_IN = {"GH_TOKEN": "", "GITHUB_TOKEN": ""}


def removal_lines(heading: str) -> list[list[str]]:
    """The `specify` lines that docs/remove.md gives under one of its headings, word for word."""
    section = re.search(rf"^### {re.escape(heading)}\n(.*?)(?=^#{{2,3}} )", read(REMOVE), re.S | re.M)
    assert section, f"{REMOVE} has no section named: {heading}"
    return [shlex.split(line.split("  #")[0]) for line in section.group(1).splitlines() if line.startswith("specify ")]


def state_of(project: Path) -> dict[str, str]:
    """Every file of a project, with the SHA-256 of its bytes."""
    return {path.relative_to(project).as_posix(): sha256(path) for path in sorted(project.rglob("*")) if path.is_file()}


def the_kits_own_commands(project: Path, profile: str, env: dict, pack: str = "") -> None:
    """`init` and `team init`, as a project runs them after the install: they write what the removal leaves."""
    for words in (["init", "--profile", profile, "--repository", "owner/name", *(["--pack", pack] if pack else [])],
                  ["team", "init", "--runtimes", "claude,copilot,sequential"]):
        done = run([sys.executable, walk.KIT, *words], project, env)
        assert done.returncode == 0, (words, said(done))


def the_guards_hook(project: Path) -> bool:
    """Whether the agent's settings in the project call the guard: Spec Kit writes that for Claude Code as a hook in .claude/settings.json."""
    settings = project / ".claude" / "settings.json"
    return settings.is_file() and GUARD in settings.read_text(encoding="utf-8")


def by_hand(project: Path, env: dict, call: dict, words: list, python=sys.executable):
    """Spec Kit's event script in the project, run as the hook's command runs it: the words that follow it there, and a tool call as JSON on standard input."""
    return subprocess.run([str(python), str(project / ".specify" / "events.py"), *words], cwd=str(project), env={**env, "CLAUDE_PROJECT_DIR": str(project)},
                          input=json.dumps(call), capture_output=True, text=True, encoding="utf-8", errors="replace")


def the_hooks_words(project: Path) -> list:
    """What the hook in the agent's settings gives Spec Kit's event script: the guard's command, the event and a time limit."""
    settings = json.loads((project / ".claude" / "settings.json").read_text(encoding="utf-8"))
    commands = [hook["command"] for entry in settings["hooks"]["PreToolUse"] for hook in entry["hooks"] if GUARD in hook.get("command", "")]
    assert len(commands) == 1, commands
    words = commands[0].split()
    return words[next(index for index, word in enumerate(words) if "events.py" in word) + 1:]


def the_guard_stops_a_write(project: Path, env: dict) -> None:
    """Run by hand as the settings give it, the hook stops a file tool's write to roles.yml and lets one to the project's source through."""
    words = the_hooks_words(project)
    assert words[:2] == [GUARD, "pre_tool_use"], words
    call = {"session_id": "by-hand", "hook_event_name": "PreToolUse", "cwd": str(project), "tool_name": "Write"}
    done = by_hand(project, env, {**call, "tool_input": {"file_path": str(project / ROLES), "content": "x"}}, words)
    assert done.returncode == 2 and "agentic path guard: " in done.stderr and "roles.yml" in done.stderr, said(done)
    done = by_hand(project, env, {**call, "tool_input": {"file_path": str(project / "src" / "app.py"), "content": "x"}}, words)
    assert done.returncode == 0 and "agentic path guard" not in done.stdout + done.stderr, said(done)


def works_a_spec(project: Path, env: dict) -> None:
    """The installed kit works one spec to its first gate and writes what a project keeps of that: a brief, the trace, a decision and an audit entry."""
    spec = project / "specs" / walk.SPEC / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(walk.SPEC_MD, encoding="utf-8", newline="\n")
    source = project / "src" / "greeting" / "hello.py"
    source.parent.mkdir(parents=True)
    source.write_text("def greet(name):\n    return f'Hello, {name}'\n", encoding="utf-8", newline="\n")
    for words in (["report", "gates"], ["gate", "--spec", walk.SPEC, "--gate", "G1"], ["brief", "--spec", walk.SPEC, "--gate", "G1", "--write"], ["trace", "--write"],
                  ["decision", "--spec", walk.SPEC, "--title", "Which greeting", "--by", "product-owner", "add"],
                  ["audit", "--log", walk.SPEC, "--actor-type", "human", "--actor-id", "owner", "--action", "read the brief for G1", "--spec", walk.SPEC]):
        done = run([sys.executable, walk.KIT, *words], project, env)
        assert done.returncode == 0, (words, said(done))


def what_the_removal_left(project: Path, was: dict[str, str], env: dict) -> None:
    """After the lines of docs/remove.md: no part, nothing of the kit in Spec Kit's lists, the project's own files as they
    were, and outside .specify/ the files the guide names and no other (REL-20)."""
    for folder in (*(f".specify/extensions/{name}" for name in EXTENSIONS), *(f".specify/presets/{name}" for name in PRESETS),
                   *(f".specify/workflows/{name}" for name in WORKFLOWS), f".specify/workflows/steps/{STEP}"):
        assert not (project / folder).exists(), f"{folder} is still there"
    for words in (["extension", "list"], ["preset", "list"], ["workflow", "list"], ["workflow", "step", "list"]):
        listed = run(["specify", *words], project, env)
        assert listed.returncode == 0 and "agentic" not in listed.stdout, (words, said(listed))

    now = state_of(project)
    assert {name: now.get(name) for name in was} == was, "a file the project had before the install is changed or gone"
    agents = sorted(path.stem for path in (project / ".specify" / "agentic" / "agents").glob("*.yml"))
    assert len(agents) >= 6, "team init wrote an agent's spec for each agent"
    named = {".github/workflows/agentic-checks.yml", *(f".claude/agents/{agent}.md" for agent in agents), *(f".github/agents/{agent}.agent.md" for agent in agents)}
    left = {name for name in now if name not in was and not name.startswith(".specify/")}
    assert left == named, f"left outside .specify/ and not named by the guide: {sorted(left - named)}; named and not there: {sorted(named - left)}"
    assert {name for name in now if name.startswith(".specify/agentic/")} >= {".specify/agentic/kit.yml", ".specify/agentic/roles.yml"}, "the project's settings stay"
    # Of Spec Kit's own files, only the copies it keeps of the catalogs it read can still name the kit.
    naming = sorted(name for name in now if name.startswith(".specify/") and not name.startswith(".specify/agentic/") and b"agentic" in (project / name).read_bytes())
    assert all(name.startswith(tuple(f"{cache}/" for cache in CACHES)) for name in naming), f"files of Spec Kit's own that still name the kit: {naming}"
    guide = read(REMOVE)
    for cache in CACHES:
        assert f"`{cache}`" in guide, f"{REMOVE} does not name the cache folder {cache}"
    for words in ("`.github/workflows/agentic-checks.yml`", "`.claude/agents/<agent>.md`", "`.github/agents/<agent>.agent.md`", "`.specify/agentic/agents/`",
                  "`.specify/agentic/`", "`.specify/extensions/.gitignore`", "**Delete it with the kit.**"):
        assert words in guide, f"{REMOVE} does not name: {words}"


@needs_the_stand_in
def test_AC_016_after_an_install_by_name_the_guides_lines_take_the_kit_out_and_leave_the_project_as_it_was(host, certificate, workshop, tmp_path):
    published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    project = a_new_project(tmp_path / "lite", env)
    was = state_of(project)
    add_the_catalogs(project, host, env)
    for line in (["specify", "bundle", "install", "agentic-lite"], ["specify", "extension", "add", "agentic-mcp"]):
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))
    the_kits_own_commands(project, "lite", env)

    lines = removal_lines("After an install by name")
    assert lines == [["specify", "extension", "disable", "agentic-team"], ["specify", "bundle", "remove", "agentic-lite"],
                     ["specify", "extension", "remove", "agentic-mcp", "--force"]], lines
    for line in lines:
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))

    catalogs = removal_lines("The catalogs, after an install by name")
    assert [line[1:line.index("catalog")] for line in catalogs] == [["extension"], ["preset"], ["workflow"], ["workflow", "step"], ["bundle"]], catalogs
    for line in catalogs:
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))
    for line in catalogs:
        listed = run([*line[:line.index("remove")], "list"], project, env)
        assert listed.returncode == 0 and "agentic-spec-kit" not in listed.stdout and host.base not in listed.stdout, (line, said(listed))

    what_the_removal_left(project, was, env)


def lines_after_the_script(profile: str, pack: str = "") -> list[list[str]]:
    """The lines docs/remove.md gives after an install by the script, for the parts that the profile and its pack have."""
    lines = removal_lines("After the install script")
    removed = [line[3] for line in lines if line[1:3] == ["extension", "remove"]]
    assert sorted(removed) == sorted(EXTENSIONS) and removed[-1] == "agentic", f"a line for each extension, the core one last: {removed}"
    assert all(line[-1] == "--force" for line in lines if line[1:3] == ["extension", "remove"]), "each answers Spec Kit's question"
    there = [*before.EXTENSIONS[profile], *([f"agentic-{pack}"] if pack else [])]
    chosen = []
    for line in lines:
        if line[1:3] == ["extension", "remove"]:
            if line[3] in there:
                chosen.append(line)
        elif line[1:3] == ["preset", "remove"]:
            assert line[3] == "agentic-lite", "the guide writes the line for Lite and says which word changes"
            chosen.append([*line[:3], f"agentic-{profile}"])
        else:
            chosen.append(line)
    assert [line[1:] for line in chosen[:4]] == [*(["workflow", "remove", name] for name in before.WORKFLOWS), ["workflow", "step", "remove", STEP]], chosen[:4]
    return chosen


def removed_after_a_script(installer, profile: str, pack: str, tmp: Path) -> None:
    """A project that an install script set up, then the guide's lines: the bundle command ends with 1, the parts go one by one."""
    name, first, last = installer
    more = ["-Profile", profile, *(["-Pack", pack] if pack else [])] if name.startswith("install.ps1") else [profile, *([pack] if pack else [])]
    assert last in (["-Profile", "lite"], ["lite"]), "the walk's installers name Lite last"
    env = {**os.environ, "GH_CONFIG_DIR": str(tmp / "no-gh-sign-in"), **NO_SIGN_IN}
    project = a_new_project(tmp, env)
    was = state_of(project)
    done = run([*first, project, *more], tmp, env)
    assert done.returncode == 0, said(done)
    the_kits_own_commands(project, profile, env, pack)

    done = run(["specify", "bundle", "remove", f"agentic-{profile}"], project, env)
    assert done.returncode == 1 and "not installed" in done.stdout + done.stderr, said(done)
    for line in lines_after_the_script(profile, pack):
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))
    what_the_removal_left(project, was, env)


@before.needs_spec_kit
@pytest.mark.parametrize("installer", walk.installers(), ids=lambda found: found[0])
def test_AC_017_after_an_install_script_the_guides_lines_take_the_kit_out_part_by_part(installer, tmp_path):
    removed_after_a_script(installer, "lite", "", tmp_path)


@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_017_the_regulated_profile_and_its_pack_go_the_same_way(tmp_path):
    removed_after_a_script(walk.installers()[0], "regulated", "hipaa", tmp_path)   # the system's own script first: on Windows, install.ps1 beyond Lite


# ── REL-28: the kit taken out of a project that has worked a spec ───────────────────────

@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_026_the_removal_leaves_what_a_project_wrote_while_it_worked_a_spec(tmp_path):
    name, first, last = walk.installers()[0]
    env = {**os.environ, "GH_CONFIG_DIR": str(tmp_path / "no-gh-sign-in"), **NO_SIGN_IN}
    project = a_new_project(tmp_path, env)
    done = run([*first, project, *last], tmp_path, env)
    assert done.returncode == 0, (name, said(done))
    the_kits_own_commands(project, "lite", env)
    works_a_spec(project, env)
    assert the_guards_hook(project), "the install script adds each extension by itself, and Spec Kit wires the guard with it"
    the_guard_stops_a_write(project, env)

    worked = state_of(project)
    for written in (f"specs/{walk.SPEC}/spec.md", f"specs/{walk.SPEC}/briefs/G1.md", f"specs/{walk.SPEC}/decision-log.yml", f"specs/{walk.SPEC}/trace-manifest.json",
                    "src/greeting/hello.py", f".specify/agentic/audit/{walk.SPEC}.jsonl", ".specify/agentic/kit.yml", ".github/workflows/agentic-checks.yml"):
        assert written in worked, f"working the spec did not write {written}"
    for line in lines_after_the_script("lite"):
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))

    now = state_of(project)
    for folder in (*(f".specify/extensions/{part}" for part in EXTENSIONS), *(f".specify/presets/{part}" for part in PRESETS),
                   *(f".specify/workflows/{part}" for part in WORKFLOWS), f".specify/workflows/steps/{STEP}"):
        assert not (project / folder).exists(), f"{folder} is still there"
    assert not set(now) - set(worked), "the removal added no file"
    # What went or changed is Spec Kit's: the parts, the kit's commands as the agent reads them, its lists, and what it wired for the path guard.
    spec_kits = (".specify/extensions/", ".specify/presets/", ".specify/workflows/", ".specify/integrations/", ".claude/skills/", ".claude/commands/")
    not_as_it_was = sorted(file for file in worked if now.get(file) != worked[file]
                           and not file.startswith(spec_kits) and file not in (".specify/extensions.yml", ".claude/settings.json", ".specify/events.py"))
    assert not not_as_it_was, f"changed or gone, and neither a part nor Spec Kit's own: {not_as_it_was}"
    assert not the_guards_hook(project), "after the install script each extension is removed by itself, and Spec Kit takes the guard's hook out with it"


# ── REL-29: the path guard after an install by name ─────────────────────────────────────

@needs_the_stand_in
def test_AC_027_after_a_bundle_the_guides_two_lines_wire_the_guard_and_the_removals_first_line_takes_it_out(host, certificate, workshop, tmp_path):
    published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    install, remove = ["specify", "bundle", "install", "agentic-lite"], ["specify", "bundle", "remove", "agentic-lite"]
    lines = by_name_lines()
    assert lines[lines.index(install) + 1:lines.index(install) + 3] == [OFF, ON], "the install guide turns the team extension off and on right after the bundle's line"
    removal = removal_lines("After an install by name")
    assert removal[:2] == [OFF, remove], "the removal guide turns it off before the bundle's line"
    dispatcher = Path(".specify") / "events.py"

    def with_the_bundle(folder: str) -> Path:
        project = a_new_project(tmp_path / folder, env)
        add_the_catalogs(project, host, env)
        done = run(install, project, env)
        assert done.returncode == 0, said(done)
        return project

    def ran(line: list, project: Path) -> None:
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))

    # A bundle's install wires no event. The guide's two lines do, and change nothing else of the project's.
    project = with_the_bundle("by-the-guide")
    the_kits_own_commands(project, "lite", env)   # the guard judges nothing until the project has its kit.yml
    assert not the_guards_hook(project) and not (project / dispatcher).exists(), "a bundle's install wired the guard: if Spec Kit now does that, the guide's two lines can go"
    before = state_of(project)
    ran(OFF, project)
    ran(ON, project)
    assert the_guards_hook(project) and (project / dispatcher).is_file(), "off and on again, the team extension has its hook in the agent's settings"
    now = state_of(project)
    assert sorted(file for file in set(before) | set(now) if before.get(file) != now.get(file)) == [
        ".claude/settings.json", ".specify/events.py", ".specify/integrations/claude.manifest.json"], "the hook, the script it calls and one list of Spec Kit's"
    the_guard_stops_a_write(project, env)

    # The removal's first line takes the hook out and keeps a key of the project's own; the bundle's line then leaves no part.
    settings = project / ".claude" / "settings.json"
    held = json.loads(settings.read_text(encoding="utf-8"))
    held["permissions"] = {"allow": ["Bash(ls:*)"]}
    settings.write_text(json.dumps(held, indent=2) + "\n", encoding="utf-8")
    ran(removal[0], project)
    assert not the_guards_hook(project) and not (project / dispatcher).exists(), "turned off, the extension's hook and its script are gone"
    assert json.loads(settings.read_text(encoding="utf-8")) == {"permissions": {"allow": ["Bash(ls:*)"]}}, "the project's own key stays, and nothing of Spec Kit's beside it"
    ran(removal[1], project)
    for part in ("agentic", "agentic-team"):
        assert not (project / ".specify" / "extensions" / part).exists(), f"{part} is still there"

    # Settings of the project's own, there before the kit: the bundle leaves them as they are, and the two lines add the guard's hook beside them.
    own = {"permissions": {"allow": ["Bash(ls:*)"]}, "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo a-hook-of-the-projects-own"}]}]}}

    def has_its_own(project: Path) -> bool:
        now = json.loads((project / ".claude" / "settings.json").read_text(encoding="utf-8"))
        return now["permissions"] == own["permissions"] and own["hooks"]["PreToolUse"][0] in now["hooks"]["PreToolUse"]

    project = a_new_project(tmp_path / "with-settings-of-its-own", env)
    settings = project / ".claude" / "settings.json"
    settings.parent.mkdir(exist_ok=True)
    settings.write_text(json.dumps(own, indent=2) + "\n", encoding="utf-8")
    was = settings.read_bytes()
    add_the_catalogs(project, host, env)
    ran(install, project)
    assert settings.read_bytes() == was, "a bundle's install leaves the project's settings as they were"
    ran(OFF, project)
    ran(ON, project)
    assert the_guards_hook(project) and has_its_own(project), "the guard's hook, beside the project's own rule and hook"

    # Without the first line, a bundle's removal leaves the hook: that is what the line is for. The hook then finds no command, and lets every call through.
    ran(remove, project)
    assert the_guards_hook(project) and (project / dispatcher).is_file(), "a bundle's removal took the hook out: if Spec Kit now does that, the removal's first line can go"
    assert has_its_own(project), "the project's own rule and hook are as they were"
    call, words = the_guides_check()
    done = by_hand(project, env, call, words)
    told = done.stdout + done.stderr   # Spec Kit's own code says that the command is gone; the event script's own resolver says nothing
    assert done.returncode == 0 and "agentic path guard" not in told, said(done)
    assert f"Event command '{GUARD}' not found" in told if importlib.util.find_spec("specify_cli") else GUARD not in told, said(done)


# ── REL-32: how to see that the guard is on, and what turns it off without a word ───────

def the_guides_check() -> tuple:
    """The line of docs/install.md, section 3, that shows whether the guard is on: the call it hands the hook, and the words after the event script."""
    section = read("docs/install.md").split("\n## 3. Check\n")[1].split("\n## ")[0]
    found = re.search(r"^echo '(\{.*\})' \| python3 \.specify/events\.py (.+); echo \$\?$", section, re.M)
    assert found, "docs/install.md, section 3, has no line that hands the guard's hook a call"
    return json.loads(found.group(1)), found.group(2).split()


@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_031_the_guides_line_shows_a_guard_that_is_on_and_a_python_without_pyyaml_turns_it_off_without_a_word(tmp_path):
    name, first, last = walk.installers()[0]
    env = {**os.environ, "GH_CONFIG_DIR": str(tmp_path / "no-gh-sign-in"), **NO_SIGN_IN}
    project = a_new_project(tmp_path, env)
    done = run([*first, project, *last], tmp_path, env)
    assert done.returncode == 0, (name, said(done))
    call, words = the_guides_check()
    assert call == {"tool_name": "Write", "tool_input": {"file_path": ROLES}}, call
    assert words == the_hooks_words(project), "the guide's line gives the event script what the hook in the agent's settings gives it"
    assert the_hooks_python(project) in ("python3", "python"), "in a project with no .venv, the hook starts the Python that the path gives"

    def nothing_said(done) -> bool:
        return done.returncode == 0 and "guard" not in done.stdout + done.stderr

    def in_front(module: str, body: str) -> dict:
        """An environment in which Python finds a module of that name before the installed one."""
        folder = tmp_path / f"in-front-{module}"
        folder.mkdir()
        (folder / f"{module}.py").write_text(body, encoding="utf-8")
        return {**env, "PYTHONPATH": os.pathsep.join(part for part in (str(folder), env.get("PYTHONPATH", "")) if part)}

    # Before init the guard judges nothing: the project has no kit.yml yet.
    assert nothing_said(by_hand(project, env, call, words)), "before init has run, the line ends with 0 and says nothing"
    the_kits_own_commands(project, "lite", env)

    # On: the line says why the write is stopped and ends with 2, whether Spec Kit's own code finds the command or the event script does by itself.
    for how, with_it in (("with the Python the tests run in", env), ("where Spec Kit cannot be imported", in_front("specify_cli", "raise ImportError('not here')\n"))):
        done = by_hand(project, with_it, call, words)
        assert done.returncode == 2 and "agentic path guard: " in done.stderr and ROLES in done.stderr, (how, said(done))

    # A Python with no PyYAML: the guard cannot load the kit. It lets the call through, and what it says of that does not get past Spec Kit's event script.
    without = in_front("yaml", "raise ImportError(\"No module named 'yaml'\")\n")
    assert nothing_said(by_hand(project, without, call, words)), "with no PyYAML the line ends with 0 and says nothing"
    alone = subprocess.run([sys.executable, str(project / ".specify" / "extensions" / "agentic-team" / "scripts" / "guard.py")], cwd=str(project), env=without,
                           input=json.dumps(call), capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert alone.returncode == 0 and "agentic path guard is not active: " in alone.stderr, said(alone)


# ── REL-33, REL-34: which Python the guard's hook starts ────────────────────────────────

def the_hooks_python(project: Path) -> str:
    """The first word of the guard's hook in the agent's settings: the Python that the hook starts, as Spec Kit picked it when it wrote the hook."""
    settings = json.loads((project / ".claude" / "settings.json").read_text(encoding="utf-8"))
    commands = [hook["command"] for entry in settings["hooks"]["PreToolUse"] for hook in entry["hooks"] if GUARD in hook.get("command", "")]
    assert len(commands) == 1, commands
    return commands[0].split()[0]


@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_033_with_a_venv_in_the_project_the_hook_starts_that_python_by_a_path_from_the_projects_root(tmp_path):
    name, first, last = walk.installers()[0]
    env = {name: value for name, value in {**os.environ, "GH_CONFIG_DIR": str(tmp_path / "no-gh-sign-in"), **NO_SIGN_IN}.items() if name != "PYTHONPATH"}
    project = a_new_project(tmp_path, env)

    # The project has a virtual environment of its own before Spec Kit writes the hook: one with no package in it.
    its_own = ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
    made = run([sys.executable, "-m", "venv", "--without-pip", project / ".venv"], project, env)
    assert made.returncode == 0 and (project / its_own).exists(), said(made)
    done = run([*first, project, *last], tmp_path, env)
    assert done.returncode == 0, (name, said(done))
    assert the_hooks_python(project) == its_own, "Spec Kit starts the hook with the project's own .venv, named from the project's root"
    the_kits_own_commands(project, "lite", env)
    call, words = the_guides_check()
    assert words == the_hooks_words(project)

    # That Python has no PyYAML: the guard cannot load the kit, lets the write through and says nothing.
    done = by_hand(project, env, call, words, python=project / its_own)
    assert done.returncode == 0 and "guard" not in done.stdout + done.stderr, said(done)

    # With PyYAML in it, the same line stops the write.
    where = run([project / its_own, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"], project, env)
    assert where.returncode == 0, said(where)
    shutil.copytree(Path(yaml.__file__).parent, Path(where.stdout.strip()) / "yaml")
    done = by_hand(project, env, call, words, python=project / its_own)
    assert done.returncode == 2 and "agentic path guard: " in done.stderr and ROLES in done.stderr, said(done)

    # The hook names that Python from the project's root. From another folder the name leads nowhere.
    (project / "src").mkdir()
    assert not (project / "src" / its_own).exists()
    bash = walk.bash_program()
    if os.name != "nt" and bash:   # the hook's whole command, as a shell starts it for a runtime: from the root it stops the write, from src/ it cannot start
        settings = json.loads((project / ".claude" / "settings.json").read_text(encoding="utf-8"))
        command = next(hook["command"] for entry in settings["hooks"]["PreToolUse"] for hook in entry["hooks"] if GUARD in hook.get("command", ""))
        ends = {}
        for folder in (project, project / "src"):
            started = subprocess.run([bash, "-c", command], cwd=str(folder), env={**env, "CLAUDE_PROJECT_DIR": str(project)}, input=json.dumps(call),
                                     capture_output=True, text=True, encoding="utf-8", errors="replace")
            ends[folder.name] = started.returncode
        assert ends == {project.name: 2, "src": 127}, ends


# ── REL-37: the guard where the project's integration is GitHub Copilot ─────────────────

COPILOT_HOOKS = ".github/hooks/speckit.json"   # where Spec Kit writes an extension's events for GitHub Copilot


def copilots_hook(project: Path) -> dict:
    """The guard's entry among the hooks that Spec Kit writes for GitHub Copilot."""
    hooks = json.loads((project / COPILOT_HOOKS).read_text(encoding="utf-8"))
    entries = [entry for entry in hooks["hooks"]["preToolUse"] if GUARD in entry.get("bash", "")]
    assert len(entries) == 1, hooks
    return entries[0]


def as_copilot_hands_it(project: Path, tool: str, path: str, as_text: bool = True, **more) -> dict:
    """A tool call under the names that GitHub's reference gives a `preToolUse` hook: the tool, and its arguments. The reference leaves the form of the
    arguments open, and an earlier page of GitHub's had them as JSON in a string, with a file's path under `path`: so both forms, and that name."""
    arguments = {"path": path, "file_text": "x"}
    return {"sessionId": "a-session", "timestamp": 1765695000000, "cwd": str(project), "toolName": tool,
            "toolArgs": json.dumps(arguments) if as_text else arguments, **more}


@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_035_for_github_copilot_spec_kit_writes_the_guards_hook_and_run_by_hand_it_stops_a_write(tmp_path):
    name, first, last = walk.installers()[0]
    env = {**os.environ, "GH_CONFIG_DIR": str(tmp_path / "no-gh-sign-in"), **NO_SIGN_IN}
    project = a_new_project(tmp_path, env, integration="copilot")
    done = run([*first, project, *last], tmp_path, env)
    assert done.returncode == 0, (name, said(done))
    the_kits_own_commands(project, "lite", env)

    # Spec Kit writes the event among Copilot's own hooks, with a command for each of its two shells, and nothing for Claude Code.
    entry = copilots_hook(project)
    assert entry["type"] == "command" and not (project / ".claude" / "settings.json").exists(), entry
    words = entry["bash"].split()
    assert words[:2] == ["python3", ".specify/events.py"] and words[2:] == the_guides_check()[1], "the bash command is the line of docs/install.md, section 3"
    assert entry["powershell"].startswith("& 'python' '.specify/events.py' ") and GUARD in entry["powershell"], entry["powershell"]

    # Run by hand with a call as Copilot hands one to a hook, the guard stops a write to roles.yml and lets one under src/ through.
    for as_text in (True, False):
        done = by_hand(project, env, as_copilot_hands_it(project, "edit", ROLES, as_text), words[2:])
        assert done.returncode == 2 and "agentic path guard: " in done.stderr and ROLES in done.stderr, (as_text, said(done))
        done = by_hand(project, env, as_copilot_hands_it(project, "create", "src/app.py", as_text), words[2:])
        assert done.returncode == 0 and "agentic path guard" not in done.stdout + done.stderr, (as_text, said(done))

    # The bash command as a shell starts it. It names the event script from the folder it starts in, and Python by the path: in src/ it ends with 2 as
    # well, for another reason, and with no python3 it ends with 127. By GitHub's reference Copilot refuses the call for each code but 0.
    bash = walk.bash_program()
    if os.name != "nt" and bash:
        (project / "src").mkdir()
        this_python, no_python = tmp_path / "this-python", tmp_path / "no-python"
        this_python.mkdir(), no_python.mkdir()
        (this_python / "python3").write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} "$@"\n', encoding="utf-8", newline="\n")
        (this_python / "python3").chmod(0o755)
        with_it = f"{this_python}{os.pathsep}{env['PATH']}"
        ends = {}
        for case, folder, path in (("the root", project, with_it), ("src", project / "src", with_it), ("no python3", project, str(no_python))):
            started = subprocess.run([bash, "-c", entry["bash"]], cwd=str(folder), env={**env, "PATH": path}, input=json.dumps(as_copilot_hands_it(project, "edit", ROLES)),
                                     capture_output=True, text=True, encoding="utf-8", errors="replace")
            ends[case] = (started.returncode, "agentic path guard: " in started.stderr, "can't open file" in started.stderr)
        assert ends == {"the root": (2, True, False), "src": (2, False, True), "no python3": (127, False, False)}, ends

    # The removal guide's lines for an install script take the hook out with the team extension.
    for line in lines_after_the_script("lite"):
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))
    assert not (project / COPILOT_HOOKS).exists() and not (project / ".specify" / "events.py").exists(), "the hook and the script it starts went with the extension"


@needs_the_stand_in
def test_AC_036_for_github_copilot_the_two_lines_write_the_hook_after_a_bundle_and_a_bundles_removal_leaves_it(host, certificate, workshop, tmp_path):
    published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    install, remove = ["specify", "bundle", "install", "agentic-lite"], ["specify", "bundle", "remove", "agentic-lite"]
    dispatcher = Path(".specify") / "events.py"

    def ran(line: list, project: Path) -> None:
        done = run(line, project, env)
        assert done.returncode == 0, (line, said(done))

    project = a_new_project(tmp_path / "for-copilot", env, integration="copilot")
    add_the_catalogs(project, host, env)
    ran(install, project)
    assert not (project / COPILOT_HOOKS).exists() and not (project / dispatcher).exists(), "a bundle's install wired the guard: if Spec Kit now does that, the two lines can go"
    before_them = state_of(project)
    ran(OFF, project)
    ran(ON, project)
    assert copilots_hook(project) and (project / dispatcher).is_file()
    now = state_of(project)
    assert sorted(file for file in set(before_them) | set(now) if before_them.get(file) != now.get(file)) == [
        COPILOT_HOOKS, ".specify/events.py", ".specify/integrations/copilot.manifest.json"], "the hook, the script it starts and one list of Spec Kit's"

    # The removal's first line takes the hook out. Without it a bundle's removal leaves the hook, which then finds no command and ends with 0.
    ran(OFF, project)
    assert not (project / COPILOT_HOOKS).exists() and not (project / dispatcher).exists()
    ran(ON, project)
    ran(remove, project)
    assert (project / dispatcher).is_file(), "a bundle's removal took the hook out: if Spec Kit now does that, the removal's first line can go"
    left = by_hand(project, env, as_copilot_hands_it(project, "edit", "src/app.py"), copilots_hook(project)["bash"].split()[2:])
    assert left.returncode == 0 and "agentic path guard" not in left.stdout + left.stderr, said(left)


def test_AC_037_the_guard_holds_a_call_shaped_as_copilots_to_the_work_in_progress_and_to_the_agent_it_names(tmp_path, monkeypatch, capsys):
    root = team.a_team_project(tmp_path)
    work, ctx = team.work, team.ctx
    work.create_from_tasks(ctx(root), team.SPEC)
    work.claim(ctx(root), team.SPEC, "T001", team.IMPL)
    held, another = "packages/shared-lib/src/index.js", "services/orders/src/index.js"   # the file of the implementer's task, and one of a task nobody holds

    # The work in progress and the files that only people and kit commands write, for Copilot's two tools that write a file.
    for tool in ("edit", "create"):
        for as_text in (True, False):
            assert work.guard(root, as_copilot_hands_it(root, tool, held, as_text)) == (True, ""), (tool, as_text)
            allowed, why = work.guard(root, as_copilot_hands_it(root, tool, another, as_text))
            assert not allowed and "outside the declared paths of the work in progress" in why, (tool, as_text, why)
            allowed, why = work.guard(root, as_copilot_hands_it(root, tool, ROLES, as_text))
            assert not allowed and "never by an agent's file tools" in why, (tool, as_text, why)
    for tool in ("view", "bash", "powershell"):   # a tool that reads, and a shell, are not judged
        assert work.guard(root, as_copilot_hands_it(root, tool, another)) == (True, ""), tool

    # The agent. Claude Code names it under agent_type; by GitHub's reference Copilot names it under agentType in this form of call. Either way the guard
    # holds the verifier to its own paths, and the implementer, who holds the task, may write its file. Release 0.7.0 read the first name alone (REL-45).
    for its_name in ("agent_type", "agentType"):
        allowed, why = work.guard(root, as_copilot_hands_it(root, "edit", held, **{its_name: team.VERIFIER}))
        assert not allowed and f"{team.VERIFIER} may not write {held}" in why, (its_name, why)
        assert work.guard(root, as_copilot_hands_it(root, "edit", held, **{its_name: team.IMPL})) == (True, ""), its_name
    assert work.agent_of({"agent_type": team.IMPL, "agentType": team.VERIFIER}) == team.IMPL, "where a call has both names, the first is read"

    # A guard that fails. It stops a file-writing call and says so, shaped as Claude Code's or as Copilot's; a tool that reads goes through (REL-46).
    (root / ".specify" / "agentic" / "kit.yml").write_text("profile: [not closed\n", encoding="utf-8", newline="\n")
    ends = {}
    for runtime, call in (("Claude Code", {"tool_name": "Write", "tool_input": {"file_path": "README.md"}, "cwd": str(root)}),
                          ("Copilot", as_copilot_hands_it(root, "create", "README.md")),
                          ("Copilot, reading", as_copilot_hands_it(root, "view", "README.md"))):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(call)))
        ends[runtime] = (team.cli(root, "guard"), "agentic path guard failed and blocked this write" in capsys.readouterr().err)
    assert ends == {"Claude Code": (2, True), "Copilot": (2, True), "Copilot, reading": (0, False)}, ends


# ── REL-38: a bundle's update leaves the hook as it was ─────────────────────────────────

@needs_the_stand_in
def test_AC_038_a_bundles_update_leaves_the_guards_hook_as_it_was_wired_or_not(certificate, tmp_path):
    host = Host(*certificate)   # a host of its own: its newest release changes under the projects
    try:
        version = published(host, ROOT, tmp_path / "first")
        env = reaching_the_stand_in_alone(certificate[0], tmp_path)
        projects = {}
        for wired in (True, False):
            project = a_project_with_the_catalogs(tmp_path / ("wired" if wired else "not-wired"), host, env)
            done = run(["specify", "bundle", "install", "agentic-lite"], project, env)
            assert done.returncode == 0, said(done)
            for line in ((OFF, ON) if wired else ()):
                done = run(line, project, env)
                assert done.returncode == 0, (line, said(done))
            the_kits_own_commands(project, "lite", env)
            assert the_guards_hook(project) is wired
            projects[wired] = project

        newer = kit_version().rsplit(".", 1)[0] + f".{int(kit_version().rsplit('.', 1)[1]) + 1}"
        kit = copy_of_the_kit(tmp_path)
        done = run([sys.executable, kit / "scripts" / "set_version.py", newer], kit)
        assert done.returncode == 0, said(done)
        assert published(host, kit, tmp_path / "second") == newer != version
        call, words = the_guides_check()
        for wired, project in projects.items():
            the_hook = {file: sha256(project / file) for file in (".claude/settings.json", ".specify/events.py") if (project / file).is_file()}
            assert len(the_hook) == (2 if wired else 0), the_hook
            for cache in CACHES:
                shutil.rmtree(project / cache)
            done = run(["specify", "bundle", "update", "agentic-lite"], project, env)
            assert done.returncode == 0, said(done)
            done = run([sys.executable, walk.KIT, "--version"], project, env)
            assert done.returncode == 0 and done.stdout.strip() == f"agentic-spec-kit {newer}", said(done)
            assert {file: sha256(project / file) for file in (".claude/settings.json", ".specify/events.py") if (project / file).is_file()} == the_hook, \
                "the update wrote or changed the hook: if Spec Kit now refreshes the events there, docs/upgrade.md says too little"
            if wired:   # the hook that was there starts the newer guard
                done = by_hand(project, env, call, words)
                assert done.returncode == 2 and "agentic path guard: " in done.stderr, said(done)
            else:       # the two lines are still to run, and still write the hook
                for line in (OFF, ON):
                    done = run(line, project, env)
                    assert done.returncode == 0, (line, said(done))
                assert the_guards_hook(project)
    finally:
        host.stop()


# ── REL-40, REL-41: the hook's powershell command, as a PowerShell starts it ────────────

def the_guides_checks() -> tuple:
    """The two lines of docs/install.md, section 3, that show whether the guard is on: the one for bash and the one for PowerShell, each as
    (the whole line, the Python it starts, the call it hands the hook, the words after the event script)."""
    section = read("docs/install.md").split("\n## 3. Check\n")[1].split("\n## ")[0]
    bash = re.findall(r"^echo '(\{.*\})' \| (\S+) \.specify/events\.py (.+); echo \$\?$", section, re.M)
    powershell = re.findall(r"^'(\{.*\})' \| (\S+) \.specify/events\.py (.+); \$LASTEXITCODE$", section, re.M)
    assert len(bash) == 1 and len(powershell) == 1, "docs/install.md, section 3, has one line for bash and one for PowerShell that hand the guard's hook a call"
    whole = [line for line in section.splitlines() if ".specify/events.py" in line and line.rstrip().endswith(("echo $?", "$LASTEXITCODE"))]
    assert len(whole) == 2, whole
    return tuple((line, python, json.loads(call), words.split()) for line, (call, python, words) in zip(whole, bash + powershell))


PIPED = '{"x":1}'   # a short text that the test of the hook's PowerShell command pipes to Python, to see what a PowerShell puts in front of it


@before.needs_spec_kit
@pytest.mark.skipif(os.name != "nt", reason="the hook's powershell command is for Windows, and the kit's tests start a PowerShell on Windows alone")
def test_AC_040_on_windows_each_powershell_starts_the_hooks_powershell_command_and_the_guard_stops_the_write(tmp_path):
    shells = [(shutil.which(program), program) for program, _ in walk.POWERSHELLS if shutil.which(program)]
    assert shells, "a Windows with no PowerShell"
    name, first, last = walk.installers()[0]
    env = {**os.environ, "GH_CONFIG_DIR": str(tmp_path / "no-gh-sign-in"), **NO_SIGN_IN}
    env["PATH"] = f"{Path(sys.executable).parent}{os.pathsep}{env['PATH']}"   # `python`, as the hook's command names it, is this Python: it has PyYAML
    project = a_new_project(tmp_path, env, integration="copilot")
    done = run([*first, project, *last], tmp_path, env)
    assert done.returncode == 0, (name, said(done))
    the_kits_own_commands(project, "lite", env)
    command = copilots_hook(project)["powershell"]
    line = the_guides_checks()[1][0]
    windows = getattr(ctypes, "windll", None)
    code_page = windows.kernel32.GetConsoleCP() if windows else None      # the console's input code page: 65001 is UTF-8, and 0 is no console

    def started(shell: str, *words: str, call: dict = None):
        return subprocess.run([shell, "-NoProfile", *words], cwd=str(project), env=env, input=json.dumps(call) if call else "",
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)

    def encoded(text: str) -> str:
        """A command as PowerShell takes one that has quotes in it: UTF-16 in base64, after -EncodedCommand."""
        return base64.b64encode(text.encode("utf-16-le")).decode("ascii")

    # Each PowerShell goes through every step before anything is held (REL-57). This test's first run, on GitHub's Windows runner on 2026-12-15, stopped at
    # the first surprise, under the second PowerShell, and what the first had done had to be worked out from the order of the steps.
    did, told = {}, {}
    for shell, program in shells:
        # The hook's command with -Command and the call on standard input. By Microsoft's pages each PowerShell hands a program's 2 back as 1, and which
        # code arrives matters: by GitHub's reference Copilot refuses the call for every code but 0, and by VS Code's its Local harness for 2 alone.
        refused = started(shell, "-Command", command, call=as_copilot_hands_it(project, "edit", ROLES))
        the_guards_own = started(shell, "-Command", command + "; exit $LASTEXITCODE", call=as_copilot_hands_it(project, "edit", ROLES))
        allowed = started(shell, "-Command", command, call=as_copilot_hands_it(project, "create", "src/app.py"))
        # A short text piped to Python, as the guide's line pipes its call. Windows PowerShell 5.1 is reported to put a byte order mark in front of what it
        # pipes where the console's input code page is UTF-8: in that first run the guide's line gave 0 under it, with the guard on.
        piped = started(shell, "-EncodedCommand", encoded(f"'{PIPED}' | python -c 'import sys; print(sys.stdin.buffer.read().hex())'"))
        # The guide's line for PowerShell.
        shown = started(shell, "-EncodedCommand", encoded(line))
        try:
            arrived = bytes.fromhex(piped.stdout.split()[-1])
        except (IndexError, ValueError):
            arrived = None
        did[program] = {"the hook's command, for a write to roles.yml": (refused.returncode, "agentic path guard: " in refused.stdout + refused.stderr),
                        "the same with `; exit $LASTEXITCODE` after it": the_guards_own.returncode,
                        "the hook's command, for a write under src/": (allowed.returncode, "agentic path guard" in allowed.stdout + allowed.stderr),
                        "the guide's line": (shown.stdout.split()[-1:], "agentic path guard: " in shown.stdout + shown.stderr),
                        "a text piped to Python": arrived}
        told[program] = {"the hook's command, for a write to roles.yml": said(refused), "the same with `; exit $LASTEXITCODE` after it": said(the_guards_own),
                         "the hook's command, for a write under src/": said(allowed), "a text piped to Python": said(piped), "the guide's line": said(shown)}
        warnings.warn(f"{program}, with the console's input code page {code_page}: the text {PIPED!r}, piped to Python, arrived as {arrived!r}")

    print("what each PowerShell did:", did)          # with a failure, pytest shows these two lines in full
    print("and what each step printed:", told)
    as_the_documents_say = {"the hook's command, for a write to roles.yml": (1, True), "the same with `; exit $LASTEXITCODE` after it": 2,
                            "the hook's command, for a write under src/": (0, False), "the guide's line": (["2"], True)}
    otherwise = {program: {step: (got, told[program][step]) for step, got in steps.items() if step in as_the_documents_say and got != as_the_documents_say[step]}
                 for program, steps in did.items()}
    assert not any(otherwise.values()), (
        "docs/limits.md and docs/install.md, section 3, say of both PowerShells that the hook's command stops the write and hands the guard's 2 back as 1, "
        "that `exit $LASTEXITCODE` keeps the 2, that a write under src/ goes through, and that the guide's line gives 2 and the guard's reason. Where a "
        "PowerShell did otherwise, say there what it does", {program: steps for program, steps in otherwise.items() if steps}, did)
    for program, steps in did.items():
        arrived = steps["a text piped to Python"]
        assert arrived is not None and arrived.lstrip(codecs.BOM_UTF8).strip() == PIPED.encode("ascii"), (
            "a text that a PowerShell pipes to a program arrives as that text, with or without a byte order mark in front of it (docs/limits.md)",
            program, arrived, told[program]["a text piped to Python"])


# ── REL-48: the guard hands over to the project's own .venv ─────────────────────────────

STARTS = "starts-of-this-python.txt"   # a virtual environment made here notes the process in this file of its own each time its Python starts


def a_python_of_its_own(folder: Path, env: dict) -> Path:
    """A virtual environment with no package in it, made from the Python the tests run in: its Python, which notes each of its starts."""
    made = run([sys.executable, "-m", "venv", "--without-pip", folder], folder.parent, env)
    python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    assert made.returncode == 0 and python.exists(), said(made)
    where = run([python, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"], folder.parent, env)
    assert where.returncode == 0, said(where)
    # A line of a .pth file that begins with `import` runs when that Python starts, and where the environment's folder goes by two names, once for each:
    # so it notes the process. (A sitecustomize.py would not do: some systems ship one of their own.)
    (Path(where.stdout.strip()) / "notes-its-starts.pth").write_text(
        f"import os; open({str(folder / STARTS)!r}, 'a', encoding='utf-8').write(str(os.getpid()) + '\\n')\n", encoding="utf-8", newline="\n")
    return python


def starts_of(python: Path) -> int:
    """How often the Python of that environment has started since the environment was made."""
    noted = python.parent.parent / STARTS
    return len(set(noted.read_text(encoding="utf-8").split())) if noted.exists() else 0


def with_pyyaml(python: Path, env: dict) -> None:
    """Give that environment PyYAML, as the tests' own Python has it."""
    where = run([python, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"], python.parent, env)
    assert where.returncode == 0, said(where)
    shutil.copytree(Path(yaml.__file__).parent, Path(where.stdout.strip()) / "yaml")


def a_project_for_copilot_with_the_kit(tmp: Path) -> tuple:
    """A project set up for GitHub Copilot, the kit installed by an install script and `init` run: the project, and an environment with no PYTHONPATH."""
    name, first, last = walk.installers()[0]
    env = {name: value for name, value in {**os.environ, "GH_CONFIG_DIR": str(tmp / "no-gh-sign-in"), **NO_SIGN_IN}.items() if name != "PYTHONPATH"}
    project = a_new_project(tmp, env, integration="copilot")
    done = run([*first, project, *last], tmp, env)
    assert done.returncode == 0, (name, said(done))
    the_kits_own_commands(project, "lite", env)
    return project, env


@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_044_where_the_hooks_python_has_no_pyyaml_the_guard_hands_over_to_the_projects_own_venv(tmp_path):
    project, env = a_project_for_copilot_with_the_kit(tmp_path)
    words = the_guides_check()[1]
    refused, allowed = as_copilot_hands_it(project, "edit", ROLES), as_copilot_hands_it(project, "create", "src/app.py")
    bare = a_python_of_its_own(tmp_path / "a-python-with-no-package", env)

    def off(done) -> bool:
        return done.returncode == 0 and "guard" not in done.stdout + done.stderr

    # No .venv in the project: the hook's Python cannot load the kit, there is no Python to hand over to, and the guard is off as it was.
    assert off(by_hand(project, env, refused, words, python=bare)), "with no .venv in the project, the hook ends with 0 and says nothing"
    alone = subprocess.run([str(bare), str(project / ".specify" / "extensions" / "agentic-team" / "scripts" / "guard.py")], cwd=str(project), env=env,
                           input=json.dumps(refused), capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert alone.returncode == 0 and alone.stderr.count("agentic path guard is not active: ") == 1, said(alone)

    # A .venv with no PyYAML either: the guard hands over once, that Python cannot load the kit either and hands over to no third, and the call goes through.
    its_own = a_python_of_its_own(project / ".venv", env)
    before_it = starts_of(its_own)
    assert off(by_hand(project, env, refused, words, python=bare)), "with a .venv that has no PyYAML, the hook ends with 0 and says nothing"
    assert starts_of(its_own) == before_it + 1, "the guard started the project's .venv once, and that Python started no other"
    before_it = starts_of(its_own)
    assert off(by_hand(project, env, refused, words, python=its_own)), "the project's .venv as the hook's own Python, with no PyYAML: off as well"
    assert starts_of(its_own) == before_it + 2, "the event script and the guard, each once: a Python does not hand over to itself"

    # With PyYAML in the project's .venv, the hook's own Python still has none: the guard hands over, and judges.
    with_pyyaml(its_own, env)
    done = by_hand(project, env, refused, words, python=bare)
    assert done.returncode == 2 and "agentic path guard: " in done.stderr and ROLES in done.stderr, said(done)
    assert off(by_hand(project, env, allowed, words, python=bare)), "a write under src/ goes through"

    # Where the hook starts the project's .venv itself, that Python judges and starts no second one: Spec Kit's event script, then the guard.
    before_it = starts_of(its_own)
    done = by_hand(project, env, refused, words, python=its_own)
    assert done.returncode == 2 and "agentic path guard: " in done.stderr, said(done)
    assert starts_of(its_own) == before_it + 2, "the event script and the guard, each once: the guard handed over to nothing"


# ── REL-49: doctor says whether the path guard is on ────────────────────────────────────

@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_045_doctor_says_whether_the_path_guard_is_on_and_ends_as_its_checks_end(tmp_path):
    project, env = a_project_for_copilot_with_the_kit(tmp_path)
    bare = a_python_of_its_own(tmp_path / "a-python-with-no-package", env)
    starts = "python" if os.name == "nt" else "python3"      # the Python that Spec Kit writes into Copilot's hook for this system
    assert copilots_hook(project)["powershell" if os.name == "nt" else "bash"].replace("& '", "").split()[0].strip("'") == starts

    def doctor(first_on_the_path: Path) -> tuple:
        """`doctor` and `doctor --json`, with that folder's Python the first on the path: what the first printed about the guard, and that the two end alike."""
        with_it = {**env, "PATH": f"{first_on_the_path}{os.pathsep}{env['PATH']}"}
        told = run([sys.executable, walk.KIT, "doctor"], project, with_it)
        as_json = run([sys.executable, walk.KIT, "doctor", "--json"], project, with_it)
        assert told.returncode == as_json.returncode, (said(told), said(as_json))
        assert isinstance(json.loads(as_json.stdout), dict) and "guard" not in as_json.stdout, "doctor --json prints its checks alone"
        assert told.stdout.count("\nThe path guard on this machine:\n") == 1, said(told)
        about = told.stdout.split("\nThe path guard on this machine:\n")[1].splitlines()
        assert about[-1] == ("  - This is what those Pythons do when `doctor` starts them from the project's root. No coding agent's runtime has run the guard "
                             "(docs/limits.md)."), about
        return about[:-1]

    with_pyyaml_first, without_it_first = Path(sys.executable).parent, bare.parent
    # The hook's Python has PyYAML: on.
    assert doctor(with_pyyaml_first) == [f"  - GitHub Copilot: on. The hook in {COPILOT_HOOKS} starts `{starts}`, and that Python has PyYAML here."]
    # It has none, and the project has no .venv: off, and what to do.
    assert doctor(without_it_first) == [
        f"  - GitHub Copilot: OFF. The hook in {COPILOT_HOOKS} starts `{starts}`, which has no PyYAML here, and the project has no `.venv` that has. The guard "
        "lets every call through and says nothing. Install PyYAML for that Python, or make a `.venv` with PyYAML in the project's root."]
    # A .venv without PyYAML changes nothing; with PyYAML in it, the guard hands over.
    its_own = a_python_of_its_own(project / ".venv", env)
    assert doctor(without_it_first)[0].startswith("  - GitHub Copilot: OFF. ")
    with_pyyaml(its_own, env)
    named = ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
    assert doctor(without_it_first) == [
        f"  - GitHub Copilot: on, by a hand-over. The hook in {COPILOT_HOOKS} starts `{starts}`, which has no PyYAML here; the guard hands over to the "
        f"project's `{named}`, which has."]
    # A hook that names a program which is not there.
    hooks = project / COPILOT_HOOKS
    as_written = hooks.read_text(encoding="utf-8")
    hooks.write_text(as_written.replace(f"'{starts}'", "'no-such-python'").replace(f"{starts} .specify", "no-such-python .specify"), encoding="utf-8", newline="\n")
    assert doctor(with_pyyaml_first) == [
        f"  - GitHub Copilot: OFF. The hook in {COPILOT_HOOKS} starts `no-such-python`, and no such program starts from the project's root. Claude Code then "
        "stops no call; GitHub Copilot, by GitHub's reference, refuses every one."]
    # No hook: not wired, and the lines that write it.
    hooks.unlink()
    assert doctor(with_pyyaml_first) == [
        f"  - GitHub Copilot: not wired. No hook in {COPILOT_HOOKS} names the guard, so nothing runs it. `specify extension disable agentic-team` and "
        '`specify extension enable agentic-team` (docs/install.md, "Install by name") write the hook.']


# ── REL-47: the note the kit prints for GitHub Copilot ──────────────────────────────────

COPILOTS_NOTE = ("judged by the pre-tool-use event script for file-writing tools, where Copilot runs the hook that Spec Kit writes for it; no run with Copilot "
                 "has shown it, and the diff check after the run is the one that counts")


def test_AC_043_the_kits_note_for_github_copilot_says_what_the_event_script_does_there(tmp_path, capsys):
    root = team.a_team_project(tmp_path)
    kit = root / ".specify" / "agentic" / "kit.yml"
    kit.write_text(kit.read_text(encoding="utf-8").replace("- sequential", "- sequential\n  - claude\n  - copilot"), encoding="utf-8", newline="\n")
    assert team.cli(root, "team", "render") == 0
    capsys.readouterr()
    assert team.cli(root, "team", "list") == 0
    listed = capsys.readouterr().out
    assert f"\nGitHub Copilot custom agents\n  tools: natively: the agent profile lists its tools\n  paths: {COPILOTS_NOTE}\n" in listed, listed
    notes = team.run(root, "CK-AGENT-SPEC").notes
    assert f"GitHub Copilot custom agents: write paths are {COPILOTS_NOTE}" in notes, notes
    assert "not enforced by the runtime" not in listed + " ".join(notes), "Spec Kit writes a hook for GitHub Copilot that starts the guard"


# ── REL-50: each bundle's archive under upstream's name as well ─────────────────────────

def test_AC_046_a_release_holds_each_bundles_archive_under_upstreams_name_with_the_same_bytes(workshop):
    out, version = built(workshop), kit_version()
    sums = dict(reversed(line.split("  ", 1)) for line in (out / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
    catalog = json.loads((out / "bundles.json").read_text(encoding="utf-8"))["bundles"]
    for name in BUNDLES:
        the_kits, upstreams = out / f"bundle-{name}-{version}.zip", out / f"{name}-{version}.zip"
        assert upstreams.read_bytes() == the_kits.read_bytes(), f"{name}: one archive under two names"
        assert sums[upstreams.name] == sums[the_kits.name] == hashlib.sha256(upstreams.read_bytes()).hexdigest(), name
        assert catalog[name]["download_url"].endswith(f"/v{version}/{the_kits.name}"), "the kit's own catalog keeps the name it had"


@before.needs_spec_kit
def test_AC_046_specify_bundle_build_gives_that_name_and_the_same_two_files(workshop, tmp_path):
    out, version = built(workshop), kit_version()
    for name, folder in BUNDLES.items():
        done = walk.run(["specify", "bundle", "build", "--path", ROOT / "bundles" / folder, "--output", tmp_path / folder], tmp_path)
        assert done.returncode == 0, (name, walk.said(done))
        assert [path.name for path in (tmp_path / folder).glob("*.zip")] == [f"{name}-{version}.zip"], "the name that upstream's guide for a listing asks for"
        with zipfile.ZipFile(tmp_path / folder / f"{name}-{version}.zip") as upstreams, zipfile.ZipFile(out / f"{name}-{version}.zip") as the_kits:
            assert sorted(upstreams.namelist()) == sorted(the_kits.namelist()) == ["README.md", "bundle.yml"], name
            for file in the_kits.namelist():
                assert upstreams.read(file) == the_kits.read(file) == (ROOT / "bundles" / folder / file).read_bytes(), (name, file)


# ── REL-51: a bundle's README says who it is for and how to start ───────────────────────

WHO_IT_IS_FOR = {   # how each bundle's README begins to say who the bundle is for
    "lite": "A team, or one person, that wants a coding agent's work to stop at human gates with little to set up. Lite needs three gates,",
    "standard": "A team with several components and several owners, that wants every gate from the spec to the release. Standard needs seven gates,",
    "regulated": "A team in a regulated field that has to show its evidence at a release. Regulated is Standard with a domain pack:",
}


def test_AC_047_each_bundles_readme_says_who_it_is_for_and_gives_the_guides_lines_and_the_first_steps():
    section = re.search(r"^### Install by name\n(.*?)(?=^#{2,3} )", read("docs/install.md"), re.S | re.M).group(1)
    lines = [line.split("  #")[0].rstrip() for line in section.splitlines() if line.startswith("specify ")]   # the guide's lines, without what it says beside them
    catalogs = [line for line in lines if " catalog add " in line]
    the_two = [line for line in lines if line.startswith(("specify extension disable ", "specify extension enable "))]
    assert len(catalogs) == 5 and the_two == ["specify extension disable agentic-team", "specify extension enable agentic-team"], lines
    for name, folder in BUNDLES.items():
        readme = read(f"bundles/{folder}/README.md")
        who = readme.split("\n**Who it is for.** ")[1].split("\n")[0]
        assert who.startswith(WHO_IT_IS_FOR[folder]) and len(who.split()) >= 30, f"{folder}: the README says who the bundle is for, and what the profile asks"
        by_name = readme.split("\n## Install by name\n")[1].split("\n## ")[0]
        blocks = [block.split("\n```")[0].splitlines() for block in by_name.split("```bash\n")[1:]]
        assert blocks == [[*catalogs, f"specify bundle install {name}"], the_two], f"{folder}: the install guide's lines, then the two that wire the guard"
        first = readme.split("\n## First steps\n")[1].split("\n## ")[0]
        for words in (f"python .specify/extensions/agentic/scripts/agentic.py init --profile {folder} --repository owner/name\n",
                      "python .specify/extensions/agentic/scripts/agentic.py doctor\n", "whether the path guard is on, on this machine",
                      "`/speckit.agentic.guide`"):
            assert words in first, f"{folder}: the first steps do not have: {words}"
        assert f"`specify bundle remove {name}`, after the line that takes the guard's hook out." in readme.split("\n## Remove\n")[1], folder
        for gone in ("No release was published", "passed on Linux with 1.4.3 and with 1.4.8"):
            assert gone not in readme, f"{folder}: the README still says: {gone}"


# ── REL-52, REL-53: version 0.7.1 and what the documents say of it ──────────────────────

def test_AC_048_every_part_carries_0_7_1_or_later_and_the_documents_say_what_the_release_mends():
    def flat(text: str) -> str:
        return " ".join(text.split())

    version, found = kit_version(), versions(ROOT)   # 0.7.1, or a later one once there is one: this test is not to stop the next release
    assert tuple(int(number) for number in version.split(".")) >= (0, 7, 1) and not not_at(version, found) and len(found) == PLACES, \
        "every part carries the release's version"
    limits, adapters, guide, upgrade = (flat(read(rel)) for rel in ("docs/limits.md", "docs/adapters/agent-runtime.md", "docs/install.md", "docs/upgrade.md"))
    guard = limits.split("- **The path guard works where the runtime has an event before each tool call")[1].split(" - **")[0]
    for words in ("A project keeps all three until it has the newer release (`docs/upgrade.md`).",
                  "`docs/install.md`, section 3, has a line that shows whether the guard is on. Since release 0.7.1 the guard hands over where the hook's Python has "
                  "no PyYAML: it starts itself once more with the project's own `.venv`, if there is one, and ends as that Python ends.",
                  "With no `.venv`, or one that has no PyYAML either, the guard is off as before, and no runtime says so.",
                  "`doctor` does since that release, for the machine it runs on: whether a hook names the guard, which Python the hook starts, and whether that Python "
                  "has PyYAML.",
                  "with Pythons made for the trial and with a shell in the runtime's place; what `doctor` says is what those Pythons do when `doctor` starts them, and "
                  "a runtime may start the hook otherwise."):
        assert words in guard, f"docs/limits.md, on the path guard, does not say: {words}"
    for words in ("Release 0.7.1 holds each bundle's archive under both names, with the same bytes, and each bundle's README says who the bundle is for, how to "
                  "install it and how to start.",
                  "What a listing still asks for is one session of a coding agent that uses an installed command, which has not been held."):
        assert words in limits, f"docs/limits.md, on the listing, does not say: {words}"
    assert ("turns it off without a word. Since release 0.7.1 the guard hands over to the project's own `.venv` where the hook's Python has no PyYAML, and "
            "`doctor` says whether the guard is on, on the machine it runs on.") in adapters, "docs/adapters/agent-runtime.md does not say that the guard hands over"
    start = guide.split("## Before you start")[1].split(" ## 1. ")[0]
    assert ("while the hook's Python is missing. Since release 0.7.1 a guard whose Python has no PyYAML first hands over to the project's own `.venv`, where "
            "there is one, and `doctor` says whether the guard is on.") in start, "docs/install.md, before the start, does not say that the guard hands over"
    check = guide.split("## 3. Check")[1].split(" ## 4. ")[0]
    assert ("the pipeline's page on GitHub has the runs since. Since release 0.7.1 `doctor` says the same of the hook as it stands in the project: whether a hook "
            "names the guard, which Python it starts, and whether that Python has PyYAML on this machine. Where it has none, `doctor` says whether the "
            "project's own `.venv` has, since the guard then hands over to it. It reports and does not fail for it: the code that `doctor` ends with is that "
            "of its checks.") in check, "docs/install.md, section 3, does not say what `doctor` says of the guard"
    by_name = upgrade.split("## From a release, by name")[1].split(" ## ")[0]
    for words in ("**From release 0.7.0 to 0.7.1.** The update brings the newer guard: it reads an agent's name as GitHub Copilot gives it, it blocks Copilot's "
                  "write where the guard itself fails, and where the hook's Python has no PyYAML it hands over to the project's own `.venv`.",
                  "It brings `doctor`'s lines on the path guard, and the note for Copilot that `CK-AGENT-SPEC` and `team list` print.",
                  "It leaves the hook as it was, and what the project wrote.",
                  "release 0.7.1 was not published, so no project had been updated from one published release to the next; the kit's tests do it against a stand-in, "
                  "between two releases built for it."):
        assert words in by_name, f"docs/upgrade.md, on an update by name, does not say: {words}"


# ── REL-54: the release workflow and the tests that are for Windows alone ───────────────

def test_AC_049_the_release_workflow_leaves_out_by_name_the_tests_that_are_for_windows_alone():
    # A test says of itself that it is for Windows alone in its reason for being skipped elsewhere. On the release workflow's Linux runner such a test
    # would be a skipped one, and the workflow stops at a skipped test: so it names each of them, and no other.
    for_windows_alone = sorted(
        f"tests/test_release_by_name.py::{name}" for name, test in list(globals().items())
        if name.startswith("test_") and any(mark.name == "skipif" and "on Windows alone" in str(mark.kwargs.get("reason", "")) for mark in getattr(test, "pytestmark", [])))
    assert for_windows_alone and all("::test_AC_040_" in name for name in for_windows_alone), for_windows_alone
    steps = {step.get("name"): step for step in load(WORKFLOWS_OF_THE_PIPELINE / "release.yml")["jobs"]["tested"]["steps"]}
    script = steps["The tests of the release, none of them skipped"]["run"]
    assert sorted(re.findall(r'--deselect "([^"]+)"', script)) == for_windows_alone, "the tests that the release workflow leaves out are the ones for Windows alone"
    assert script.count("--deselect") == len(for_windows_alone) and 'grep -q "skipped" release-tests.txt' in script, "and a skipped test still stops the job"
    command = " ".join(line.strip().rstrip("\\").strip() for line in script.splitlines() if not line.strip().startswith("#")).split(" if grep")[0]
    assert command.startswith("python -m pytest tests/test_release_by_name.py -q -rs --deselect ") and command.endswith("| tee release-tests.txt"), command


# ── REL-55: how the guard reads the call it is handed ───────────────────────────────────

GUARDS_SCRIPT = ROOT / "extensions" / "agentic-team" / "scripts" / "guard.py"
MARK = codecs.BOM_UTF8   # the three bytes EF BB BF: a byte order mark, as UTF-8 has it


def test_AC_050_the_guard_reads_its_call_as_utf_8_with_or_without_a_byte_order_mark(tmp_path, monkeypatch, capsys):
    root = team.a_team_project(tmp_path)
    held, another = "packages/shared-lib/src/café.js", "services/orders/src/index.js"   # the first task's file, and the file of a task that nobody holds
    tasks = root / "specs" / team.SPEC / "tasks.md"
    tasks.write_text(tasks.read_text(encoding="utf-8").replace("packages/shared-lib/src/index.js", held), encoding="utf-8", newline="\n")
    team.git(root, "commit", "-q", "-am", "the first task is on a file with a letter outside ASCII in its name")
    team.work.create_from_tasks(team.ctx(root), team.SPEC)
    team.work.claim(team.ctx(root), team.SPEC, "T001", team.IMPL)

    def a_write_to(path: str) -> str:
        return json.dumps({"tool_name": "Write", "tool_input": {"file_path": path}}, ensure_ascii=False)   # the letter as it is, and not as é

    def handed(data: bytes, streams: str) -> tuple:
        """The guard's script as Spec Kit's event script starts it, from the project's root with the call on standard input, under a Python whose
        standard streams have that encoding: how it ended, and what it said."""
        done = subprocess.run([sys.executable, str(GUARDS_SCRIPT)], cwd=str(root), env={**os.environ, "PYTHONIOENCODING": streams}, input=data,
                              capture_output=True, timeout=300)
        return done.returncode, (done.stdout + done.stderr).decode(streams, errors="replace")

    # Spec Kit's event script hands the call on in UTF-8, whatever the system's own text is. cp1252 stands here for a system whose text is not UTF-8, as
    # Windows is: there release 0.7.0's guard misread the task's own file and refused the write. And behind a byte order mark it read no call at all.
    for streams in ("utf-8", "cp1252"):
        for mark in (b"", MARK):
            where = (streams, "behind a byte order mark" if mark else "with nothing in front of it")
            code, words = handed(mark + a_write_to(ROLES).encode("utf-8"), streams)
            assert code == 2 and "agentic path guard: " in words and "never by an agent's file tools" in words, (where, code, words)
            assert handed(mark + a_write_to(held).encode("utf-8"), streams) == (0, ""), (where, "the task's own file, with a letter outside ASCII in its name")
            code, words = handed(mark + a_write_to(another).encode("utf-8"), streams)
            assert code == 2 and f"{another} is outside the declared paths of the work in progress" in words, (where, code, words)

    # Bytes that are not UTF-8 are read as the system's own text, as every call was read before.
    assert handed(a_write_to(held).encode("cp1252"), "cp1252") == (0, ""), "a call in the system's own text, which is not UTF-8"
    # What is no JSON is judged as an empty call, as before: the guard ends with 0 and says nothing (docs/limits.md says so).
    for no_call in (b"this is no call", MARK, b""):
        assert handed(no_call, "utf-8") == (0, ""), no_call

    # A text stream with no bytes under it, as a test's own; a terminal; and no standard input at all.
    monkeypatch.setattr(sys, "stdin", io.StringIO("﻿" + a_write_to(ROLES)))
    assert team.cli(root, "guard") == 2 and "agentic path guard: " in capsys.readouterr().err

    class ATerminal(io.StringIO):
        def isatty(self) -> bool:
            return True

    assert team.work.call_from(ATerminal("typed by a person")) == "{}" and team.work.call_from(None) == "{}", "at a terminal, and with no standard input, there is no call"


@before.needs_spec_kit
@pytest.mark.skipif(not walk.installers(), reason="no install script can run here: neither bash nor, on Windows, a PowerShell")
def test_AC_050_through_spec_kits_event_script_a_call_behind_a_byte_order_mark_is_stopped_as_one_without(tmp_path):
    project, env = a_project_for_copilot_with_the_kit(tmp_path)
    call, words = the_guides_check()
    as_bytes = json.dumps(call).encode("utf-8")
    ends = {}
    for name, data in (("with nothing in front of it", as_bytes), ("behind a byte order mark", MARK + as_bytes),
                       ("behind one, with a carriage return and a line feed after it, as a PowerShell pipes a text", MARK + as_bytes + b"\r\n")):
        done = subprocess.run([sys.executable, str(project / ".specify" / "events.py"), *words], cwd=str(project), env=env, input=data, capture_output=True,
                              timeout=300)
        ends[name] = (done.returncode, b"agentic path guard: " in done.stderr and ROLES.encode("ascii") in done.stderr)
    assert set(ends.values()) == {(2, True)}, ends


# ── REL-56: the Python that `doctor` asks ───────────────────────────────────────────────

def test_AC_051_doctor_asks_the_python_that_a_shell_finds_on_the_path(tmp_path, monkeypatch):
    from agentic_kit_team import guard_report as report

    one, two, three = (tmp_path / name for name in ("one", "two", "three"))
    for folder in (one, two, three):
        folder.mkdir()
    (two / "python.EXE").write_text("", encoding="utf-8")
    assert report.first_on([str(one), str(two)], ["python.COM", "python.EXE"]) == str(two / "python.EXE"), "the folder that has it"
    (one / "python.BAT").write_text("", encoding="utf-8")
    assert report.first_on([str(one), str(two)], ["python.COM", "python.EXE", "python.BAT"]) == str(one / "python.BAT"), "a folder's place counts before a name's"
    (one / "python.EXE").write_text("", encoding="utf-8")
    assert report.first_on([str(one), str(two)], ["python.COM", "python.EXE", "python.BAT"]) == str(one / "python.EXE"), "in one folder, the names in their order"
    (three / "python.EXE").mkdir()
    assert report.first_on([str(three), str(two)], ["python.EXE"]) == str(two / "python.EXE"), "a folder of that name is no program"
    assert report.first_on([str(three)], ["python.EXE"]) is None and report.first_on([], ["python.EXE"]) is None, "nowhere"
    monkeypatch.chdir(two)
    assert report.first_on(["", str(three)], ["python.EXE"]) is None, "an empty entry of the path is not the current folder"

    # Windows' rules, on whatever system this runs: the folders of PATH in their order, the name with each ending of PATHEXT in its order, and a name
    # that has an ending as it is.
    as_windows = {"PATH": os.pathsep.join(["", str(three), str(one), str(two)]), "PATHEXT": os.pathsep.join([".COM", ".EXE", ".BAT"])}
    assert report.where_a_shell_finds("python", windows=True, env=as_windows) == str(one / "python.EXE")
    assert report.where_a_shell_finds("python.BAT", windows=True, env=as_windows) == str(one / "python.BAT")
    assert report.where_a_shell_finds("no-such-python", windows=True, env=as_windows) is None
    assert report.where_a_shell_finds("python", windows=True, env={"PATH": str(two)}) == str(two / "python.EXE"), "with no PATHEXT, the endings that Windows has"
    assert report.where_a_shell_finds("python", windows=True, env={"PATHEXT": ".EXE"}) is None, "with no PATH, nowhere"

    # This system's own rules. A stand-in under the name of the hook's Python is first on the path and ends with 3: it "has no PyYAML". The Python that
    # asks has PyYAML. On Windows a program that started `python` by its bare name would get the Python next to itself, and the answer would be that
    # one's: so it was in the release's first run there, and `doctor` said "on" for a guard that was off.
    starts = "python" if os.name == "nt" else "python3"

    def a_program_that_ends_with(code: int, folder: Path) -> Path:
        folder.mkdir(exist_ok=True)
        if os.name == "nt":
            program = folder / f"{starts}.bat"
            program.write_text(f"@exit /b {code}\r\n", encoding="ascii", newline="")
        else:
            program = folder / starts
            program.write_text(f"#!/bin/sh\nexit {code}\n", encoding="ascii", newline="\n")
            program.chmod(0o755)
        return program

    as_it_was = os.environ.get("PATH", "")
    first = tmp_path / "first-on-the-path"
    a_program_that_ends_with(3, first)
    monkeypatch.setenv("PATH", f"{first}{os.pathsep}{as_it_was}")
    found = report.where_a_shell_finds(starts)
    assert found is not None and Path(found).parent == first, found
    assert report.has_pyyaml(starts, tmp_path) is False, "the stand-in on the path is asked, and not the Python that asks"
    a_program_that_ends_with(0, first)
    assert report.has_pyyaml(starts, tmp_path) is True
    assert report.has_pyyaml("no-such-python-anywhere", tmp_path) is None, "a name that the path does not have"

    # What the search gives is what is started: a stand-in that the path does not have at all.
    monkeypatch.setenv("PATH", as_it_was)
    elsewhere = a_program_that_ends_with(3, tmp_path / "not-on-the-path")
    monkeypatch.setattr(report, "where_a_shell_finds", lambda program: str(elsewhere))
    assert report.has_pyyaml(starts, tmp_path) is False, "the file that the search gave is the one that is started"


# ── REL-58: what the documents say of the release's first run on Windows ────────────────

def test_AC_052_the_documents_say_what_the_first_run_on_windows_showed_and_what_mends_it():
    def flat(text: str) -> str:
        return " ".join(text.split())

    limits, guide, adapters, upgrade = (flat(read(rel)) for rel in ("docs/limits.md", "docs/install.md", "docs/adapters/agent-runtime.md", "docs/upgrade.md"))
    point = limits.split("- **The release's first run on Windows found two faults, and both were mended before the release.**")[1].split(" - **")[0]
    for words in ("It was the run of pull request 27, on GitHub's Windows runner, on 2026-12-15.",
                  "`doctor` started the hook's Python by its bare name, and on Windows a program that does so gets the `python.exe` next to itself before the "
                  "path is looked at, by Microsoft's documentation of `CreateProcess`.",
                  "So `doctor` said \"on\" for a hook whose Python had no PyYAML. It now starts the file that a shell finds on the path.",
                  "the line of `docs/install.md`, section 3, gave 0 under Windows PowerShell 5.1 with the guard on, and 2 under PowerShell 7.",
                  "By reports of others, Windows PowerShell 5.1 puts a byte order mark in front of what it pipes to a program where the console's input code "
                  "page is UTF-8, and PowerShell 7 does not.",
                  "Behind such a mark the call was no JSON to the guard, which judged an empty call and let the write through; that much was tried on Linux, "
                  "through Spec Kit's event script.",
                  "The guard now reads the call as UTF-8, with or without the mark.",
                  "The bytes themselves were not seen in that run: the kit's test now notes in its run's warnings what a PowerShell pipes.",
                  "Where the system's own text is not UTF-8, as on Windows, the guard misread a file's name with a letter outside ASCII, and refused a write to "
                  "the very file that the work in progress holds; tried on Linux, with Python's standard streams set to cp1252.",
                  "A call that is no JSON at all still passes unjudged, and nothing says so.",
                  "started with `-Command`, with the call on standard input, it stopped the write and came back as 1 under Windows PowerShell 5.1, and, by the "
                  "order in which the test takes them, under PowerShell 7 before it.",
                  "A hook's command pipes nothing, so no mark stood in front of that call.",
                  "When this was written, on 2026-12-15, the mended tests had not run on Windows; the pipeline's page on GitHub has the runs since."):
        assert words in point, f"docs/limits.md, on the release's first run on Windows, does not say: {words}"
    check = guide.split("## 3. Check")[1].split(" ## 4. ")[0]
    assert ("of its checks. The line for PowerShell first ran on GitHub's Windows runner, on 2026-12-15. Under PowerShell 7 it gave 2. Under Windows PowerShell "
            "5.1 it gave 0 with the guard on: by reports of others that PowerShell puts a byte order mark in front of what it pipes where the console's input "
            "code page is UTF-8, and the guard could not read a call behind one. Release 0.7.1's guard reads the call with or without the mark. Since that run "
            "`doctor` asks the Python that a shell finds on the path: on Windows it had asked the Python that it ran in (`docs/limits.md`).") in check, \
        "docs/install.md, section 3, does not say what its line for PowerShell gave in its first run"
    assert ("let Copilot's through. The guard reads the call that a runtime hands it as UTF-8, with or without a byte order mark in front of it, since release "
            "0.7.1. Release 0.7.0 read it as the system's own text: behind such a mark it judged an empty call, and on Windows it misread a file's name with a "
            "letter outside ASCII (`docs/limits.md`). A call that is no JSON at all passes unjudged in both.") in adapters, \
        "docs/adapters/agent-runtime.md does not say how the guard reads its call"
    assert ("`team list` print. The newer guard also reads the call that a runtime hands it as UTF-8, with or without a byte order mark in front of it. It "
            "leaves the hook as it was, and what the project wrote.") in upgrade, "docs/upgrade.md does not name the reading among what the update brings"


# ── REL-60 to REL-62: release 0.7.1 is published, and what ran against GitHub ───────────

SUMS_OF_0_7_1 = "f3907d410555b578258518f74d36085520f2d8f98d85cde85783d669d5743050"   # of the list of release 0.7.1's 28 files, as the release job printed it


def test_AC_057_the_documents_say_that_release_0_7_1_is_published_and_what_ran_against_github():
    def flat(text: str) -> str:
        return " ".join(text.split())

    limits, guide, upgrade, places, notes = (flat(read(rel)) for rel in ("docs/limits.md", "docs/install.md", "docs/upgrade.md", WHERE_THINGS_ARE, "docs/release-notes.md"))
    readme = flat(read("README.md"))   # the table "Where things are" is a document of its own since 2026-12-16 (RBR-6)
    by_name = limits.split("## A release that installs by name")[1].split(" ## ")[0]

    # REL-60: the release itself.
    point = by_name.split("- **Release 0.7.1 is published since 2026-12-16.**")[1].split(" - **")[0]
    for words in ("The owner pushed the tag `v0.7.1` on the head of `main` that day at 00:48 UTC, and published the draft that the release job made at 01:14 UTC.",
                  "It holds 28 files.",
                  f"the list that the job printed has the SHA-256 `{SUMS_OF_0_7_1}`, a clone of the tag builds the same list byte for byte, and the SHA-256 that "
                  "GitHub shows for each file of the draft gives that list again.",
                  "Downloaded from GitHub a minute after the publishing, each file has the SHA-256 that `SHA256SUMS` lists. Nothing is signed.",
                  "The publishing started the release check by itself, which no publishing had done before: the point on the script, below, has that run.",
                  "Six projects that had installed release 0.7.0 by name from GitHub, before the publishing, were then updated to release 0.7.1 as "
                  "`docs/upgrade.md` gives the lines, on Linux: the three bundles, each with Spec Kit 1.5.0 and with 1.4.3.",
                  "They are the first updates from one published release to the next.",
                  "In five of them the update ran within the hour for which Spec Kit keeps a catalog: it ended with 1 and Spec Kit's words on a version that the "
                  "catalog has no release for, and went through once the four cache folders were removed.",
                  "In a copy of one of them, put back to its state with release 0.7.0, that first try changed no file.",
                  "In the sixth the update ran after the hour, with nothing removed, and went through at once.",
                  "After each update every part was the kit's at the tag `v0.7.1`, file for file; the hook and what the project had written were as before; and "
                  "the guard stopped a write that came behind a byte order mark, which release 0.7.0's guard had let through in the same project.",
                  "GitHub answered that machine's requests as signed in: asked for its allowance, it gave 15,000 requests an hour, where a person without a "
                  "sign-in gets 60. So GitHub's limit could refuse no line there.",
                  "Not tried: an update against GitHub on Windows or on macOS, and an update that GitHub refuses for its limit."):
        assert words in point, f"docs/limits.md, on release 0.7.1, does not say: {words}"
    for words in ("Run 49686870953, on 2026-12-16, was on the tag `v0.7.1`, which stood on the head of `main`: the 60 tests of the release passed, with one left "
                  "out by its name and none skipped, and both jobs built the same 28 files.",
                  "It was the job's first run since a test for Windows alone is left out by its name (REL-54).",
                  "What has not run on GitHub is a step that stops the job",
                  "On 2026-12-16 both were seen against GitHub, between release 0.7.0 and release 0.7.1, on Linux: within the hour `specify bundle update` "
                  "stopped in five projects, the three bundles with Spec Kit 1.5.0 and the Lite and Regulated bundles with 1.4.3, and went through with the "
                  "folders removed; after the hour it went through as it is, for the Standard bundle with 1.4.3; and `specify extension update agentic-mcp`, "
                  "answered with `y`, moved the MCP server to the newer release, with both Spec Kit releases.",
                  "Its third run, on 2026-12-16, was the first that a publishing started: the owner published release 0.7.1 at 01:14 UTC, and run 49690885507 "
                  "began three seconds later, for the tag `v0.7.1`.",
                  "All six jobs passed, on Linux, Windows and macOS, each with Spec Kit 1.4.3 and with 1.5.0: in each the three bundles installed by name from "
                  "GitHub, file for file what the kit has at the tag, the guide's two lines wired the path guard, and every part was removed again.",
                  "In three of the jobs, on Linux with both Spec Kit releases and on Windows with 1.4.3, GitHub refused the Regulated bundle's install for its "
                  "limit, and the same line, run once more, installed: since that run the second try has met GitHub's own refusal."):
        assert words in by_name, f"docs/limits.md, on the release that installs by name, does not say: {words}"

    assert ("On 2026-12-16 release 0.7.1 was published, and the publishing started the release check by itself: the lines above installed the three bundles from "
            "GitHub on Linux, Windows and macOS, each with Spec Kit 1.5.0 and with 1.4.3, file for file what the kit has at the tag `v0.7.1`. In three of the six "
            "jobs GitHub refused one install for its limit, and the same line, run once more, installed (`docs/limits.md`).") in guide, \
        "docs/install.md does not say what ran against GitHub when release 0.7.1 was published"
    assert "release 0.7.0 is published since that day (`docs/limits.md`). Release 0.7.1 is published since 2026-12-16." in upgrade
    assert ("A bundle installs by its name from a published release of the kit; the newest, 0.7.1, is published since 2026-12-16, and release 0.7.0 is published "
            "since 2026-12-13. |") in places, "docs/where-things-are.md does not name the newest release"
    assert "Newest release 0.7.1, published on 2026-12-16." in readme or "newest release 0.7.1, published on 2026-12-16." in readme, \
        "README.md does not name the newest release"
    assert ('(`docs/install.md`, "Install by name"); release 0.7.0 is published since 2026-12-13. Release 0.7.1 is published since 2026-12-16.') in notes

    # REL-61: what the second run of pull request 27 showed.
    first_run = limits.split("- **The release's first run on Windows found two faults, and both were mended before the release.**")[1].split(" - **")[0]
    for words in ("They ran there later that day, in the pull request's second run and in the run of `main` after the merge, and passed.",
                  "Those runs showed the bytes: with the console's input code page 65001, the text `{\"x\":1}` piped to Python arrived under PowerShell 7 as it "
                  "was sent, with the line end that PowerShell adds, and under Windows PowerShell 5.1 behind the three bytes `EF BB BF`.",
                  "So since those runs the byte order mark is from a run, on GitHub's Windows runner, and no longer from reports alone.",
                  "In the same runs the install guide's line gave 2 and the guard's reason under both PowerShells, `doctor` said that the guard is off where the "
                  "first Python on the path has no PyYAML, and the test took each PowerShell through every step of the hook's command."):
        assert words in first_run, f"docs/limits.md, on the release's first run on Windows, does not say: {words}"
    check = guide.split("## 3. Check")[1].split(" ## 4. ")[0]
    assert ("In the pull request's second run, the same day, the line gave 2 under both PowerShells, and the kit's test noted what each pipes: with the console's "
            "input code page 65001, Windows PowerShell 5.1 put the three bytes of a byte order mark in front of the text, and PowerShell 7 put nothing "
            "there.") in check, "docs/install.md, section 3, does not say what the second run showed"

    # REL-62: what an update between two published releases changed and left.
    by_a_name = upgrade.split("## From a release, by name")[1].split(" ## What an update changes, as seen")[0]
    for words in ("Release 0.7.1 was published on 2026-12-16, and six projects that had installed release 0.7.0 by name from GitHub were updated that day: \"What "
                  "an update changes, as seen\", below, has what the update changed and what it left.",
                  "Tried against GitHub on 2026-12-16, on Linux, between release 0.7.0 and release 0.7.1, in six projects: the three bundles, each with Spec Kit "
                  "1.5.0 and with 1.4.3.",
                  "In five of them the update ran about 17 minutes after the project had read its catalogs, and about 3 minutes after release 0.7.1 was "
                  "published.",
                  "It ended with 1 and said: `Extension 'agentic' is pinned to version 0.7.1 in the bundle manifest, but its catalog has no release for that "
                  "version (it advertises 0.7.0).` With the four folders removed it ended with 0.",
                  "In the sixth, the Standard bundle with Spec Kit 1.4.3, the update ran after the hour, with nothing removed, and ended with 0.",
                  "In the two projects with the Lite bundle, `specify extension update agentic-mcp`, answered with `y`, moved the MCP server from 0.7.0 to "
                  "0.7.1."):
        assert words in by_a_name, f"docs/upgrade.md, on an update from a release, does not say: {words}"
    seen = upgrade.split("## What an update changes, as seen")[1].split(" ## What was never tried")[0]
    for words in ("**In a project that installed by name, from release 0.7.0 to release 0.7.1.** Seen on 2026-12-16, on Linux, in the six projects of \"From a "
                  "release, by name\", above.",
                  "Each had installed release 0.7.0 from GitHub with the lines of the install guide, the two lines for the path guard among them, had run `init` "
                  "and `team init`, and was committed whole before the update.",
                  "- Every part of the bundle was the kit's at the tag `v0.7.1` afterwards, file for file, and the installed kit said `agentic-spec-kit 0.7.1`. "
                  "One file of the team extension is new with that release.",
                  "- Changed by Spec Kit outside the kit's parts: one line in each of the kit's commands under `.claude/skills/`, the version; "
                  "`.specify/bundle-records.json`; the registries of extensions, presets, workflows and steps; the four cache folders, which Spec Kit filled "
                  "again; and, for the Standard and Regulated bundles, `.specify/extensions.yml`, where the same hooks stand in another order.",
                  "- Not changed: `.claude/settings.json` and `.specify/events.py`, so the guard stayed wired; and every file under `.specify/agentic/`, which is "
                  "what the project had written.",
                  "- `check` said the same before and after, line for line, but for the note on GitHub Copilot's custom agents, which release 0.7.1 words anew. "
                  "`doctor` said the same and added its lines on the path guard: `Claude Code: on`.",
                  "- Run by hand as the hook runs it, a write to `.specify/agentic/roles.yml` ended with 2 before the update and after it. The same write behind "
                  "a byte order mark ended with 0 before the update, without a word, and with 2 after it."):
        assert words in seen, f"docs/upgrade.md, on what an update changes, does not say: {words}"
    never = upgrade.split("## What was never tried")[1]
    assert ("- **An update by name against GitHub on Windows or on macOS, and one that GitHub refuses for its limit.** Against GitHub an update has run on Linux "
            "alone, on 2026-12-16, from release 0.7.0 to release 0.7.1 (\"From a release, by name\", above), on a machine whose requests GitHub answered as "
            "signed in, so that its limit on requests without a sign-in could refuse no line. Against a stand-in for GitHub's release host the kit's tests update "
            "a project on Windows and on macOS as well.") in never, "docs/upgrade.md does not say what of an update by name was never tried"


    # What the release put out of date: no document says it of today.
    for rel, said in (("docs/limits.md", limits), ("docs/install.md", guide), ("docs/upgrade.md", upgrade), ("README.md", readme), (WHERE_THINGS_ARE, places)):
        for gone in ("It is the one release there is", "since there is one release", "has run twice, on 2026-12-13, and passed both times",
                     "Not seen: a line that GitHub itself refused", "has met the imitation and the tests' stand-in, and not yet GitHub's own refusal"):
            assert gone not in said, f"{rel} still says: {gone}"


# ── REL-21: a published release tried where it is published ─────────────────────────────

CHECK = ROOT / "scripts" / "check_release.py"
RELEASE_CHECK = WORKFLOWS_OF_THE_PIPELINE / "release-check.yml"
PARTS_OF = {"lite": 7, "standard": 11, "regulated": 12}


def of_profile(told: str, profile: str) -> str:
    """What the script said of one profile: the lines under its name."""
    found = re.search(rf"^{profile}:\n((?:  .*\n|       .*\n)+)", told, re.M)
    assert found, f"the script said nothing of {profile}:\n{told[-1500:]}"
    return found.group(1)


@needs_the_stand_in
def test_AC_018_the_release_check_installs_each_bundle_by_name_holds_it_to_the_kit_and_removes_it(host, certificate, workshop, tmp_path):
    version = published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    asked_before = len(host.asked)
    done = run([sys.executable, CHECK, "--repository", host.base], tmp_path, env)
    assert done.returncode == 0, said(done)
    assert "FAIL" not in done.stdout, done.stdout[-1500:]
    for profile, parts in PARTS_OF.items():
        told = of_profile(done.stdout, profile)
        for words in ("a new Spec Kit project", "the install guide gives five catalog lines", f"specify bundle install agentic-{profile}",
                      f"{parts} parts, file for file the kit's", f"the installed kit says agentic-spec-kit {version}", "the installed kit's init",
                      f"specify bundle remove agentic-{profile}", "no part is left",
                      "specify extension disable agentic-team", "specify extension enable agentic-team", f"wired into the agent's settings: {GUARD}",
                      "specify extension disable agentic-team, before the removal", "no event of the kit's is left in the agent's settings"):
            assert f"  ok   {words}\n" in told, (profile, words, told)
        assert "  note " not in told, "the kit's own install guide has the lines, so the guard is held"
        for words in ("specify extension add agentic-mcp", "agentic-mcp, file for file the kit's", "specify extension remove agentic-mcp --force"):
            assert (f"  ok   {words}\n" in told) == (profile == "lite"), "what the guide adds by name beside a bundle is tried once, with Lite"
    assert f"Release {version} installs by name from {host.base}" in done.stdout
    asked = host.asked[asked_before:]
    assert asked[0] == f"{host.REPOSITORY}/releases/latest/download/bundles.json", "it first reads which release is the newest there"
    assert sum(1 for path in asked if path == f"{host.REPOSITORY}/releases/download/v{version}/extension-agentic-{version}.zip") == 3, "the core extension, once for each profile"


@needs_the_stand_in
def test_AC_018_the_release_check_names_a_file_that_is_not_the_kits_and_ends_with_1(host, certificate, workshop, tmp_path):
    published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    kit = copy_of_the_kit(tmp_path)
    shutil.copytree(ROOT / "docs", kit / "docs")   # the script reads the install guide of the kit it holds the files to
    of_the_bundle, beside_it = "extensions/agentic-team/extension.yml", "extensions/agentic-mcp/extension.yml"   # a part of the bundle, and what the guide adds by name
    for changed in (of_the_bundle, beside_it):
        with (kit / changed).open("ab") as file:
            file.write(b"\n# not what the release has\n")
    done = run([sys.executable, CHECK, "--repository", host.base, "--kit", kit, "--profile", "lite"], tmp_path, env)
    assert done.returncode == 1, said(done)
    told = of_profile(done.stdout, "lite")
    assert "  FAIL 7 parts, file for file the kit's\n" in told and f"       .specify/{of_the_bundle}: " in told, told
    assert "  FAIL agentic-mcp, file for file the kit's\n" in told and f"       .specify/{beside_it}: " in told, told
    assert "  ok   no part is left\n" in told, "the other steps still ran"
    assert f"2 not as it should be:\n  lite: .specify/{of_the_bundle}: " in done.stdout and f"\n  lite: .specify/{beside_it}: " in done.stdout, done.stdout[-600:]
    assert "standard:" not in done.stdout and "regulated:" not in done.stdout, "one profile was asked for"


@needs_the_stand_in
def test_AC_018_the_release_check_ends_with_2_and_makes_no_project_when_it_cannot_start(host, certificate, workshop, tmp_path):
    version = published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)

    # A kit of another version than the newest release there.
    other = version.rsplit(".", 1)[0] + f".{int(version.rsplit('.', 1)[1]) + 1}"
    kit = copy_of_the_kit(tmp_path)
    shutil.copytree(ROOT / "docs", kit / "docs")
    done = run([sys.executable, kit / "scripts" / "set_version.py", other], kit)
    assert done.returncode == 0, said(done)
    work = tmp_path / "kept"
    done = run([sys.executable, CHECK, "--repository", host.base, "--kit", kit, "--keep", work], tmp_path, env)
    assert done.returncode == 2 and "not the same release" in done.stderr and version in done.stderr and other in done.stderr, said(done)
    assert not work.exists(), "no project was made"

    # A host with no release.
    done = run([sys.executable, CHECK, "--repository", f"{host.web}/nobody/nothing", "--keep", work], tmp_path, env)
    assert done.returncode == 2 and "could not be read" in done.stderr, said(done)
    assert not work.exists()

    # No Spec Kit on the PATH.
    empty = tmp_path / "an-empty-path"
    empty.mkdir()
    done = run([sys.executable, CHECK, "--repository", host.base, "--keep", work], tmp_path, {**env, "PATH": str(empty)})
    assert done.returncode == 2 and "`specify` is not on the PATH" in done.stderr, said(done)
    assert not work.exists()


def test_AC_018_the_release_check_holds_a_file_as_these_tests_do_cr_lf_in_a_workflow_on_windows_alone(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("check_release", CHECK)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    project, kit = tmp_path / "project", tmp_path / "kit"
    pairs = [(".specify/workflows/flow", "workflows/flow", True), (".specify/extensions/part", "extensions/part", False)]
    lines = b"one\ntwo\n"
    for folder in (kit / "workflows" / "flow", kit / "extensions" / "part", project / ".specify" / "workflows" / "flow", project / ".specify" / "extensions" / "part"):
        folder.mkdir(parents=True)
        (folder / "file.yml").write_bytes(lines)
    # What Python and a file manager leave beside a part's files is no file of the part, on either side.
    (project / ".specify" / "extensions" / "part" / "__pycache__").mkdir()
    (project / ".specify" / "extensions" / "part" / "__pycache__" / "code.cpython-312.pyc").write_bytes(b"compiled")
    (kit / "extensions" / "part" / ".DS_Store").write_bytes(b"a file manager's")
    assert check.not_the_kits(project, kit, pairs) == []

    workflow, part = project / ".specify" / "workflows" / "flow" / "file.yml", project / ".specify" / "extensions" / "part" / "file.yml"
    workflow.write_bytes(lines.replace(b"\n", b"\r\n"))
    for windows, found in ((True, 0), (False, 1)):
        monkeypatch.setattr(check, "WINDOWS", windows)
        differ = check.not_the_kits(project, kit, pairs)
        assert len(differ) == found and all(line.startswith(".specify/workflows/flow/file.yml: ") for line in differ), (windows, differ)
        assert (differ == []) == is_the_kits_workflow(workflow.read_bytes(), lines, on_windows=windows), "as these tests hold a workflow's file"
    workflow.write_bytes(b"one\r\ntwo\n")
    monkeypatch.setattr(check, "WINDOWS", True)
    assert len(check.not_the_kits(project, kit, pairs)) == 1, "some line ends CR LF and some not is no file of the kit's, on Windows too"
    workflow.write_bytes(lines)

    part.write_bytes(lines.replace(b"\n", b"\r\n"))
    for windows in (True, False):
        monkeypatch.setattr(check, "WINDOWS", windows)
        assert [line.split(": ")[0] for line in check.not_the_kits(project, kit, pairs)] == [".specify/extensions/part/file.yml"], "an extension's file is the kit's bytes on every system"
    part.unlink()
    (project / ".specify" / "workflows" / "flow" / "left-behind.tmp").write_bytes(b"x")
    assert check.not_the_kits(project, kit, pairs) == [".specify/workflows/flow/left-behind.tmp: no file of the kit's", ".specify/extensions/part/file.yml: not installed"]


# ── REL-24: a line that GitHub refuses for its limit runs once more ────────────────────

REFUSED = "GitHub refused the first try for its limit on requests without a sign-in"


@needs_the_stand_in
def test_AC_022_a_line_refused_for_githubs_limit_runs_once_more_in_the_same_project_and_no_third_time(host, certificate, workshop, tmp_path):
    version = published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    file = f"extension-agentic-team-{version}.zip"   # the Lite bundle's second extension, as in the Windows job of 2026-12-13: the core one is fetched by then
    address = f"{host.REPOSITORY}/releases/download/v{version}/{file}"
    line = "specify bundle install agentic-lite"
    beside, its_line = f"extension-agentic-mcp-{version}.zip", "specify extension add agentic-mcp"   # what the guide adds by name beside a bundle
    try:
        # Each refused once: the same line runs once more, in the same project, and installs. The bundle's line, and the extension's.
        host.refuse.update({file: 1, beside: 1})
        asked_before = len(host.asked)
        done = run([sys.executable, CHECK, "--repository", host.base, "--profile", "lite"], tmp_path, env)
        assert done.returncode == 0, said(done)
        told = of_profile(done.stdout, "lite")
        for ran_twice in (line, its_line):
            assert f"  ok   {ran_twice}\n       at the second try: {REFUSED}\n" in told, told
        assert "FAIL" not in done.stdout and "  ok   7 parts, file for file the kit's\n" in told and "  ok   no part is left\n" in told, told
        assert "  ok   agentic-mcp, file for file the kit's\n" in told, told
        assert f"\n{REFUSED}, and the line ran once more:\n  lite: {line}\n  lite: {its_line}\n" in done.stdout, done.stdout[-800:]
        assert f"Release {version} installs by name from {host.base}" in done.stdout
        asked = host.asked[asked_before:]
        assert asked.count(address) == 2 and host.refuse[file] == 0, "refused at the first try, given at the second"
        assert asked.count(f"{host.REPOSITORY}/releases/download/v{version}/{beside}") == 2 and host.refuse[beside] == 0, "the extension's file too"

        # Refused every time: two tries and no third, and the line has failed.
        host.refuse[file], asked_before = 9, len(host.asked)
        done = run([sys.executable, CHECK, "--repository", host.base, "--profile", "lite"], tmp_path, env)
        assert done.returncode == 1, said(done)
        told = of_profile(done.stdout, "lite")
        failed = f"{line}: {REFUSED}, which says nothing of the release, and the second try: exit 1: "
        assert f"  FAIL {line}\n       {failed}" in told, told
        assert "file for file" not in told and "no part is left" not in told, "nothing was installed, so the profile's other steps did not run"
        assert f"\n{REFUSED}, and the line ran once more:\n  lite: {line}\n" in done.stdout
        assert f"\n1 not as it should be:\n  lite: {failed}" in done.stdout, done.stdout[-1200:]
        assert host.asked[asked_before:].count(address) == 2 and host.refuse[file] == 7, "two tries, and no third"
    finally:
        host.refuse.clear()


def test_AC_023_only_githubs_refusal_for_its_limit_gets_a_second_try_however_the_console_broke_its_words(monkeypatch):
    spec = importlib.util.spec_from_file_location("check_release", CHECK)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)

    def ended(code: int, out: str = "", err: str = ""):
        return subprocess.CompletedProcess(["specify"], code, out, err)

    # As Spec Kit 1.5.0 said it at 200 columns on 2026-12-13, the refusal imitated: the words are on two lines.
    as_it_came = ("Error: Failed to install bundle 'agentic-standard': Failed to download extension from "
                  "https://api.github.com/repos/imatiqul/agentic-spec-kit/releases/assets/872858829: HTTP Error 403: rate limit \nexceeded. No changes were recorded.\n")
    for done in (ended(1, as_it_came), ended(1, "Downloading...\n", as_it_came), ended(2, "HTTP Error 403: rate limit exceeded"),
                 ended(1, "HTTP Error 403: rate\n   limit\r\n exceeded."), ended(1, "HTTP Error 403: rate lim\nit exceeded")):   # a narrow console breaks a word too
        assert check.refused_for_the_limit(done), (done.stdout, done.stderr)
    for done in (ended(0, as_it_came), ended(0, "", as_it_came), ended(1), ended(1, "HTTP Error 403: Forbidden"), ended(1, "HTTP Error 404: Not Found"),
                 ended(1, "rate limit"), ended(1, "the limit was exceeded")):
        assert not check.refused_for_the_limit(done), (done.returncode, done.stdout, done.stderr)

    line = (["specify", "bundle", "install", "agentic-lite"], "a project")

    def tried(*results):
        """What `fetch` gives when the line ends as `results` say, try after try; and each run of the line."""
        left, ran = list(results), []

        def run_in_its_place(words, cwd):
            ran.append((list(words), cwd))
            return left.pop(0)

        monkeypatch.setattr(check, "run", run_in_its_place)
        return check.fetch(*line), ran

    passed, refused, refused_again, otherwise = ended(0, "installed"), ended(1, as_it_came), ended(1, "", as_it_came), ended(1, "HTTP Error 404: Not Found")
    (done, first), ran = tried(refused, passed, passed)
    assert done is passed and first is refused and ran == [line, line], "refused, then run once more: the second try's result, and the first try's beside it"
    (done, first), ran = tried(refused, refused_again, passed)
    assert done is refused_again and first is refused and ran == [line, line], "refused twice: no third try"
    (done, first), ran = tried(otherwise, passed)
    assert done is otherwise and first is None and ran == [line], "a failure in other words gets no second try"
    (done, first), ran = tried(passed, passed)
    assert done is passed and first is None and ran == [line], "a line that passed ran once"

    # What the script says of the second try: that it passed, or what it gave, whatever the first try had said.
    assert check.after_a_refusal("specify x", passed) == (True, "specify x", [f"at the second try: {REFUSED}"])
    assert check.after_a_refusal("specify x", otherwise) == (
        False, "specify x", [f"specify x: {REFUSED}, which says nothing of the release, and the second try: exit 1: HTTP Error 404: Not Found"])


# ── REL-30: the script holds the guard, where the guide of the kit has the lines ─────────

@needs_the_stand_in
def test_AC_028_the_release_check_says_what_it_does_not_hold_and_names_a_guard_that_is_not_wired(host, certificate, workshop, tmp_path):
    published(host, ROOT, workshop / "for-the-stand-in")
    env = reaching_the_stand_in_alone(certificate[0], tmp_path)
    steps = ("specify extension disable agentic-team", "specify extension enable agentic-team", f"wired into the agent's settings: {GUARD}",
             "specify extension disable agentic-team, before the removal", "no event of the kit's is left in the agent's settings")
    off, on = (f"{' '.join(line)} " for line in (OFF, ON))

    def with_a_guide(folder: str, without: tuple) -> Path:
        """A copy of the kit whose install guide lacks some of its lines for an install by name."""
        kit = copy_of_the_kit(tmp_path / folder)
        shutil.copytree(ROOT / "docs", kit / "docs")
        guide = kit / "docs" / "install.md"
        text = guide.read_text(encoding="utf-8")
        kept = [line for line in text.splitlines(keepends=True) if not line.startswith(without)]
        assert len(kept) == len(text.splitlines()) - len(without), "each of those lines was in the guide once"
        guide.write_text("".join(kept), encoding="utf-8", newline="")
        return kit

    # A guide with neither line, as at the tag v0.7.0: the script says that the guard is not held, and that is no failure.
    done = run([sys.executable, CHECK, "--repository", host.base, "--kit", with_a_guide("as-at-the-first-tag", (off, on)), "--profile", "lite"], tmp_path, env)
    assert done.returncode == 0, said(done)
    told = of_profile(done.stdout, "lite")
    assert "  note the install guide of this version has no lines that wire an extension's events into the agent's settings, so that is not held\n" in told, told
    assert not [words for words in steps if words in told], "none of the guard's steps ran"
    assert "  ok   7 parts, file for file the kit's\n" in told and "  ok   no part is left\n" in told and "FAIL" not in done.stdout, told

    # A guide that turns the extension off and not on again: the guard is not wired, and the script names it.
    done = run([sys.executable, CHECK, "--repository", host.base, "--kit", with_a_guide("off-and-not-on", (on,)), "--profile", "lite"], tmp_path, env)
    assert done.returncode == 1, said(done)
    told = of_profile(done.stdout, "lite")
    assert f"  FAIL wired into the agent's settings: {GUARD}\n       not wired into the agent's settings: {GUARD}\n" in told, told
    assert "  ok   specify extension disable agentic-team\n" in told and "specify extension enable" not in told, told
    assert f"\n  lite: not wired into the agent's settings: {GUARD}" in done.stdout, done.stdout[-800:]
    assert "  ok   no part is left\n" in told and "  ok   no event of the kit's is left in the agent's settings\n" in told, "the other steps still ran"

    # A guide that turns the extension on and not off. On, as it is after the bundle, it gets no hook. Adding the MCP extension by name then wires the guard on the
    # way, and at the removal nothing turns the extension off: the hook stays, and the script names it.
    done = run([sys.executable, CHECK, "--repository", host.base, "--kit", with_a_guide("on-and-not-off", (off,)), "--profile", "lite"], tmp_path, env)
    assert done.returncode == 1, said(done)
    told = of_profile(done.stdout, "lite")
    assert "  ok   specify extension enable agentic-team\n" in told and "specify extension disable" not in told, told
    assert f"  FAIL wired into the agent's settings: {GUARD}\n       not wired into the agent's settings: {GUARD}\n" in told, told
    assert f"  FAIL no event of the kit's is left in the agent's settings\n       still in the agent's settings: {GUARD}\n" in told, told
    assert f"\n  lite: still in the agent's settings: {GUARD}" in done.stdout, done.stdout[-800:]
    assert "  ok   no part is left\n" in told, told


def test_AC_029_the_script_reads_the_guards_command_from_the_manifests_and_takes_it_for_wired_where_the_settings_call_it(tmp_path):
    spec = importlib.util.spec_from_file_location("check_release", CHECK)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)

    for profile in PARTS_OF:
        assert check.events_of(ROOT, profile) == [GUARD], f"{profile}: the team's guard, and no other command"
    # A kit of its own: a bundle of two extensions, one with two events and one with none.
    kit = tmp_path / "kit"
    for extension, events in (("with-events", {"pre_tool_use": {"command": "speckit.b.guard"}, "session_start": {"command": "speckit.a.greet"}}), ("without", None)):
        (kit / "extensions" / extension).mkdir(parents=True)
        (kit / "extensions" / extension / "extension.yml").write_text(yaml.safe_dump({"extension": {"id": extension}, **({"events": events} if events else {})}), encoding="utf-8")
    (kit / "bundles" / "lite").mkdir(parents=True)
    (kit / "bundles" / "lite" / "bundle.yml").write_text(yaml.safe_dump({"provides": {"extensions": [{"id": "with-events"}, {"id": "without"}]}}), encoding="utf-8")
    assert check.events_of(kit, "lite") == ["speckit.a.greet", "speckit.b.guard"]

    project, other = tmp_path / "project", "speckit.other.command"
    settings, dispatcher = project / ".claude" / "settings.json", project / ".specify" / "events.py"
    assert (check.SETTINGS, check.DISPATCHER) == (Path(".claude") / "settings.json", Path(".specify") / "events.py")
    assert check.named_in_settings(project, [GUARD]) == [] and check.wired(project, [GUARD]) == [], "no settings"
    settings.parent.mkdir(parents=True)
    hook = {"type": "command", "command": f'python3 "${{CLAUDE_PROJECT_DIR}}/.specify/events.py" {GUARD} pre_tool_use 60', "__speckit_event__": True}
    settings.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [hook]}]}}), encoding="utf-8")
    assert check.named_in_settings(project, [GUARD, other]) == [GUARD], "the settings name the guard, and not the other command"
    assert check.wired(project, [GUARD, other]) == [], "named, and the script that the settings call is not there"
    dispatcher.parent.mkdir(parents=True)
    dispatcher.write_text("", encoding="utf-8")
    assert check.wired(project, [GUARD, other]) == [GUARD]
    settings.write_text(json.dumps({"permissions": {"allow": ["Bash(ls:*)"]}}), encoding="utf-8")
    assert check.named_in_settings(project, [GUARD]) == [] and check.wired(project, [GUARD]) == [], "settings of the project's own, with no hook of the kit's"


# ── REL-22: the workflow that runs it on each system ────────────────────────────────

def test_AC_019_the_release_check_workflow_reads_only_and_runs_the_script_on_three_systems_with_two_spec_kits():
    assert RELEASE_CHECK.is_file(), "there is no .github/workflows/release-check.yml"
    text, workflow = RELEASE_CHECK.read_text(encoding="utf-8"), load(RELEASE_CHECK)
    code = "\n".join(line.split("   #")[0] for line in text.splitlines() if not line.lstrip().startswith("#"))   # the file without its comments
    on = workflow.get("on", workflow.get(True))   # YAML reads a bare `on` as the truth value
    assert on == {"release": {"types": ["published"]},
                  "workflow_dispatch": {"inputs": {"tag": {"description": on["workflow_dispatch"]["inputs"]["tag"]["description"], "required": True, "type": "string"}}}}, on
    assert workflow["permissions"] == {"contents": "read"} and list(workflow["jobs"]) == ["installs"]
    job = workflow["jobs"]["installs"]
    assert "permissions" not in job and isinstance(job.get("timeout-minutes"), int)
    assert not re.search(r"^\s*[a-z-]+:\s*write\b", text, re.M), "no write permission anywhere in the file"
    for word in ("secrets.", "github.token", "GITHUB_TOKEN", "GH_TOKEN", "pull_request", "schedule", "push:"):
        assert word not in code, f"the workflow names {word}"

    tests = load(WORKFLOWS_OF_THE_PIPELINE / "tests.yml")
    upstream = read("extensions/agentic/scripts/agentic_kit/upstream.py")
    oldest, newest = (re.search(rf'^{name} = "([^"]+)"', upstream, re.M).group(1) for name in ("OLDEST", "NEWEST_TESTED"))
    matrix = job["strategy"]["matrix"]
    assert job["strategy"]["fail-fast"] is False and job["runs-on"] == "${{ matrix.system }}"
    assert sorted(matrix["system"]) == sorted({other["runs-on"] for other in tests["jobs"].values()}), "the systems of tests.yml"
    assert matrix["speckit"] == [oldest, newest], "the oldest release the kit supports and the newest it was tested with"

    steps = job["steps"]
    pinned = {step["uses"] for other in tests["jobs"].values() for step in other["steps"] if "uses" in step}
    uses = [step["uses"] for step in steps if "uses" in step]
    assert set(uses) <= pinned and all(len(action.split("@")[1]) == 40 for action in uses), "every action is one tests.yml uses, at the same commit"
    checkouts = [step["with"] for step in steps if "actions/checkout@" in str(step.get("uses"))]
    assert checkouts == [{"persist-credentials": False},
                         {"ref": "${{ github.event.release.tag_name || inputs.tag }}", "path": "at-the-tag", "persist-credentials": False}], checkouts
    assert all("${{" not in str(step.get("run", "")) for step in steps), "a value reaches a command through the environment, never pasted into it"
    runs = [step for step in steps if "run" in step]
    assert [step["run"] for step in runs] == ['python -m pip install "pyyaml==6.0.3" "specify-cli==$SPECKIT"', "python scripts/check_release.py --kit at-the-tag"]
    assert runs[0]["env"] == {"SPECKIT": "${{ matrix.speckit }}"} and runs[0]["shell"] == "bash" and "env" not in runs[1]
    assert not any(word in step["run"] for step in runs for word in ("pytest", "gh ")), "no test, and nothing that needs a sign-in"


# ── REL-23: the documents ───────────────────────────────────────────────────────────

def test_AC_020_the_documents_name_the_removal_the_script_and_the_workflow_and_say_what_has_not_run():
    def flat(text: str) -> str:
        return " ".join(text.split())

    limits = flat(read("docs/limits.md"))
    by_name = limits.split("## A release that installs by name")[1].split(" ## ")[0]
    for words in ("- **A script tries a published release where it is published, and a workflow runs it on three systems. Its first run, on 2026-12-13, passed in four jobs "
                  "of six, and in the other two GitHub's limit refused one install; its second, the same day, passed in all six** (REL-21, REL-22, REL-24, REL-27).",
                  "runs the install guide's five catalog lines as they are written, installs the bundle by its name, holds every installed file to the kit's",
                  "On 2026-12-13 it ran against release 0.7.0 on GitHub, on Linux, with Spec Kit 1.5.0 and with 1.4.3, and ended with 0 both times.",
                  "`.github/workflows/release-check.yml` runs it on Linux, Windows and macOS, each with both of those Spec Kit releases, "
                  "when a release is published and when a person starts it for a tag.",
                  "The owner started it again that day at 22:01 UTC, on the commit that has that change (run 49169764767): all six jobs passed, on Linux, Windows and "
                  "macOS, each with Spec Kit 1.4.3 and with 1.5.0.",
                  "The kit's tests run the script against the stand-in.",
                  "- **The kit can be taken out of a project again, and that was tried on new projects and on one that had worked a spec** (`docs/remove.md`, REL-19, "
                  "REL-20, REL-28).",
                  "After an install by name one command removes a bundle's parts, and five more take the catalogs out of the project's lists; "
                  "after the install script each part goes by its own command.",
                  "No file that the project had before the install is touched.",
                  "of it the pipeline's file has to be deleted by hand: it calls a script that is gone",
                  "No command of the kit removes anything.",
                  "Tried on Linux on 2026-12-13, with Spec Kit 1.5.0 and 1.4.3, and by the kit's tests. On 2026-12-14 it was tried on a project that had worked a spec to its "
                  "first gate, set up by the script and by name: no part was left, and the 31 files that the project had written were as they had been; a test now does "
                  "the same after the install script. Not tried: a project with a long history, with several specs, gates that people approved and a pipeline that ran.",
                  "- **The kit is in none of upstream's community catalogs.** Asking for that is the owner's. Upstream's guide for a listing, read on 2026-12-13, "
                  "asks for a bundle's file under the name `<id>-<version>.zip`",
                  "release 0.7.0 has the same two files as `bundle-<id>-<version>.zip`"):
        assert words in by_name, f"docs/limits.md, on the release that installs by name, does not say: {words}"
    assert "once a release exists" not in limits, "a release exists"

    remove = flat(read(REMOVE))
    for words in ("- **On Linux, on 2026-12-13, with Spec Kit 1.5.0 and 1.4.3.**", "Each time no file of the new project was changed or gone",
                  "The kit's pipeline runs those tests on Linux, Windows and macOS. They first ran on Windows and on macOS on 2026-12-13, in the run of pull request 21, "
                  "and passed; in that run `install.ps1` set up the Regulated profile with the HIPAA pack for the first time. The pipeline's page on GitHub has the runs since.",
                  "- **Not tried.** A project with a long history: several specs, gates that people approved, a pipeline that ran.",
                  "A project with catalogs of its own beside the kit's.",
                  "`specify bundle remove` ends with 1 and says that the bundle is not installed",
                  "The number is 0 where the kit's catalog is the only one the project added.",
                  "After an install by name, four cache folders still hold the copies it made of the kit's catalogs",
                  "Nothing in them is installed, and they can be deleted. Nothing else of Spec Kit's names the kit once the lines of section 1 have run."):
        assert words in remove, f"{REMOVE} does not say: {words}"

    guide, upgrade, readme, places = (flat(read(rel)) for rel in ("docs/install.md", "docs/upgrade.md", "README.md", WHERE_THINGS_ARE))
    assert "**Out again.** `docs/remove.md` has the lines that take the kit out of a project, after either way of installing, and says what stays." in guide
    assert "To take the kit out of a project instead, see `docs/remove.md`." in upgrade
    assert "| To take the kit out again | [`docs/remove.md`](docs/remove.md) |" in readme, "the README's map does not name the removal"
    for words in ("| `docs/remove.md` | How to take the kit out of a project again, what stays, and what was tried. |",
                  "and `check_release.py`, which tries a published release where it is published: each bundle installed by its name, held to the kit's files and removed again. |",
                  "| `.github/workflows/release-check.yml` | Runs `scripts/check_release.py` on Linux, Windows and macOS, each with the oldest Spec Kit the kit supports "
                  "and the newest it was tested with, when a release is published and when a person starts it for a tag",
                  "It can only read. It first ran on 2026-12-13, for release 0.7.0: four of its six jobs passed, and in the other two GitHub's limit on requests without "
                  "a sign-in refused one install; the script now runs such a line once more (`docs/limits.md`). Its second run, the same day with that change, passed in "
                  "all six jobs. Its page on GitHub has the runs since. |",
                  "| `docs/release-notes.md` | What each slice contains, and each change since. Release 0.7.0 is published since 2026-12-13, and release "
                  "0.7.1 since 2026-12-16. |"):
        assert words in places, f"docs/where-things-are.md does not say: {words}"
    assert "nothing has been released" not in readme and "nothing has been released" not in places

    def head(path: Path, ends: str) -> str:
        return flat(" ".join(line.lstrip("# ") for line in path.read_text(encoding="utf-8").split(ends)[0].splitlines()))

    script = head(ROOT / "scripts" / "install.sh", "\nset -euo pipefail\n")
    assert "From a published release of the kit the bundle installs by its name instead, with no clone" in script and "docs/remove.md says how the parts are taken out again." in script
    assert "published none" not in script and "cannot be installed by its name" not in script, "the kit has published its catalogs"
    assert "Once it is, release-check.yml installs it by name from GitHub on three systems." in head(RELEASE, "\nname: release\n")
    check = head(RELEASE_CHECK, "\nname: release check\n")
    for words in ("It runs when a release is published, and when a person starts it and names the tag of the newest release.",
                  "The checkouts do not keep the workflow's token and no other step is given it",
                  "It first ran on 2026-12-13, for v0.7.0: four of its six jobs passed, and in the other two GitHub refused one install for its limit on requests "
                  "without a sign-in, 60 an hour for one address.",
                  "The script now runs such a line once more (REL-24): Spec Kit then takes each file from its own address. Its second run, the same day with that "
                  "change, passed in all six jobs. Its page on GitHub has the runs since."):
        assert words in check, f"the head of release-check.yml does not say: {words}"



# ── REL-25, REL-26: what to do at GitHub's limit, and the release check's first run ───

def test_AC_024_the_documents_say_what_to_do_at_githubs_limit_and_what_the_first_run_showed():
    def flat(text: str) -> str:
        return " ".join(text.split())

    guide = flat(re.search(r"^### Install by name\n(.*?)(?=^#{2,3} )", read("docs/install.md"), re.S | re.M).group(1))
    point = next((part for part in guide.split(" - **") if part.startswith("When a line stops with `rate limit exceeded`, run it again.**")), "")
    assert point, "docs/install.md, on installing by name, has no point that starts with what to do when a line stops at GitHub's limit"
    for words in ("Nothing was installed; after a bundle's line Spec Kit says so: `No changes were recorded`.",
                  "Spec Kit asks GitHub's API twice, first for the release and then for the file",
                  "Without a sign-in GitHub answers 60 such requests an hour for one address",
                  "a bundle takes 14 (Lite), 22 (Standard) or 24 (Regulated)",
                  "Refused at the first request of a pair, Spec Kit takes the file from its own address and goes on. Refused at the second, the line ends with "
                  "`HTTP Error 403: rate limit exceeded`.",
                  "Run again right away, it finds every first request refused, takes each file from its own address, and installs.",
                  "On 2026-12-13 two jobs of the kit's release check stopped that way, at one bundle each.",
                  "With the refusal imitated on Linux at the same requests, the same line run again installed every part, file for file, with Spec Kit 1.5.0 and with 1.4.3.",
                  "a token that it finds in `GH_TOKEN` or `GITHUB_TOKEN`", "the kit has not tried that."):
        assert words in point, f"docs/install.md, in that point, does not say: {words}"
    assert ("The same evening the kit's release check ran for the first time and installed the three bundles from GitHub on macOS, with Spec Kit 1.5.0 and with 1.4.3, "
            "on Windows with 1.5.0 and on Linux with 1.4.3: the first installs from GitHub on Windows and on macOS. In its other two jobs one install stopped at "
            "GitHub's limit, as the point above on `rate limit exceeded` says.") in guide, "docs/install.md does not say what the release check's first run showed"

    # The numbers the guide gives are the kit's: two requests for each archive and each workflow that a bundle brings, and for the bundle's own archive.
    for profile, requests in (("lite", 14), ("standard", 22), ("regulated", 24)):
        provides = load(ROOT / "bundles" / profile / "bundle.yml")["provides"]
        assert 2 * (1 + sum(len(provides.get(kind, [])) for kind in ("extensions", "presets", "workflows"))) == requests, profile

    limits = flat(read("docs/limits.md"))
    by_name = limits.split("## A release that installs by name")[1].split(" ## ")[0]
    for words in ("The owner started it for `v0.7.0` that day at 17:39 UTC (run 49141794114).",
                  "On macOS with both Spec Kit releases, on Windows with 1.5.0 and on Linux with 1.4.3, every bundle installed by name from GitHub, file for file what the "
                  "kit has at the tag, and was removed again: the first installs from GitHub on Windows and on macOS, on GitHub's runners.",
                  "On Linux with 1.5.0 the Standard bundle's install stopped, and on Windows with 1.4.3 the Regulated bundle's, each at one file with "
                  "`HTTP Error 403: rate limit exceeded`; the other bundles passed in both jobs.",
                  "The script now runs such a line once more, at once, and says that it did; a line that fails at the second try too has failed.",
                  "In one of them the stand-in refuses a file as GitHub did.",
                  "- **An install by name can stop at GitHub's limit on requests without a sign-in, and the same line run again then installs** (REL-24, REL-25).",
                  "Spec Kit 1.4.3 and 1.5.0 ask GitHub's API twice: for the release, and then for the file.",
                  "Without a sign-in GitHub answers 60 such requests an hour for one address, and a bundle takes 14, 22 or 24.",
                  "refused at the second, it ends the line with `HTTP Error 403: rate limit exceeded` and leaves no part in the project",
                  "So a line stops where the last request that GitHub answers is the first of a pair, and the same line, run again, installs",
                  "tried on Linux on 2026-12-13 with the refusal imitated at the requests of the two jobs, with both Spec Kit releases",
                  "Seen on 2026-12-16, in three jobs of the release check's third run: a line that GitHub itself refused, run again in the same project, "
                  "installed. Not seen: an update refused that way; and the answer 429",
                  "A token in `GH_TOKEN` or `GITHUB_TOKEN`, which Spec Kit sends to GitHub, was not tried.",
                  "It is upstream's to change: Spec Kit could take the file's own address when the API refuses the file, as it does when the API refuses the release.",
                  "On 2026-12-13, when this was written, nobody had told upstream.",
                  "The kit's pipeline first ran those tests on Windows and on macOS that day, in the run of pull request 21, and they passed."):
        assert words in by_name, f"docs/limits.md, on the release that installs by name, does not say: {words}"
    assert ("Since 2026-12-13 the tests also run `install.ps1` with the Regulated profile and the HIPAA pack, where they take the kit out of a project again, and that "
            "passed on GitHub's Windows runner the same day, in the run of pull request 21. It has not been run with the Standard profile.") in limits

    readme, places, whole_guide = flat(read("README.md")), flat(read(WHERE_THINGS_ARE)), flat(read("docs/install.md"))
    assert ("the PowerShell one first ran there on 2026-11-26, with the Lite profile, and since 2026-12-13 a test runs it with the Regulated profile and the HIPAA pack "
            "as well.") in places, "docs/where-things-are.md does not say what the PowerShell install script has run with"
    assert ("The PowerShell script first ran on 2026-11-26, on a Windows runner in the kit's own pipeline, with the Lite profile. Since 2026-12-13 a test also runs it "
            "there with `regulated` and `-Pack hipaa`, and that passed the same day; with `standard` it has never been run.") in whole_guide

    # What the first run and the run of pull request 21 put out of date: no document says it of today.
    head = flat(" ".join(line.lstrip("# ") for line in RELEASE_CHECK.read_text(encoding="utf-8").split("\nname: release check\n")[0].splitlines()))
    for rel, text in (("docs/limits.md", limits), ("docs/install.md", whole_guide), ("README.md", readme), (WHERE_THINGS_ARE, places), (REMOVE, flat(read(REMOVE))),
                      ("the head of release-check.yml", head)):
        for gone in ("workflow had not run", "it had not run; its page", "had not run on 2026-12-13", "they had run on Linux alone",
                     "Not tried against GitHub that day: any of it on Windows or macOS", "fetched the files was not looked at",
                     "only with the Lite profile", "has never been run with another profile"):
            assert gone not in text, f"{rel} still says: {gone}"


# ── REL-27: the release check's second run ─────────────────────────────────────────────

def test_AC_025_the_documents_say_that_the_second_run_passed_in_all_six_jobs_and_that_no_line_was_refused():
    def flat(text: str) -> str:
        return " ".join(text.split())

    limits, guide, readme, places = (flat(read(rel)) for rel in ("docs/limits.md", "docs/install.md", "README.md", WHERE_THINGS_ARE))
    by_name = limits.split("## A release that installs by name")[1].split(" ## ")[0]
    for words in ("its second, the same day, passed in all six** (REL-21, REL-22, REL-24, REL-27).",
                  "The owner started it again that day at 22:01 UTC, on the commit that has that change (run 49169764767): all six jobs passed, on Linux, Windows and macOS, "
                  "each with Spec Kit 1.4.3 and with 1.5.0.",
                  "No line was refused in that run, so none ran twice: the second try had met the imitation and the tests' stand-in, and not yet GitHub's own refusal. "
                  "Its third run, on 2026-12-16,",
                  "since that run the second try has met GitHub's own refusal. Its page on GitHub has the runs since."):
        assert words in by_name, f"docs/limits.md, on the release that installs by name, does not say: {words}"
    assert ("as the point above on `rate limit exceeded` says. Its second run, later that day, passed in all six jobs: the three systems, each with both Spec Kit "
            "releases.") in guide, "docs/install.md does not say that the second run passed"
    assert "Its second run, the same day with that change, passed in all six jobs. Its page on GitHub has the runs since. |" in places
    head = flat(" ".join(line.lstrip("# ") for line in RELEASE_CHECK.read_text(encoding="utf-8").split("\nname: release check\n")[0].splitlines()))
    assert "Its second run, the same day with that change, passed in all six jobs. Its page on GitHub has the runs since." in head

    # What the second run put out of date: no document says it of today.
    for rel, text in (("docs/limits.md", limits), ("docs/install.md", guide), ("README.md", readme), (WHERE_THINGS_ARE, places), ("the head of release-check.yml", head)):
        for gone in ("had still to pass", "had the script's second try yet"):
            assert gone not in text, f"{rel} still says: {gone}"


# ── REL-29, REL-31: the documents ───────────────────────────────────────────────────────

def test_AC_030_the_documents_give_the_guards_lines_and_say_what_was_tried_on_a_worked_project():
    def flat(text: str) -> str:
        return " ".join(text.split())

    lines = by_name_lines()
    bundle, mcp = ["specify", "bundle", "install", "agentic-lite"], ["specify", "extension", "add", "agentic-mcp"]
    assert lines[lines.index(bundle):] == [bundle, OFF, ON, mcp], "off and on again, after the bundle's line and before the MCP extension's"
    assert removal_lines("After an install by name")[0] == OFF, "the removal after an install by name begins by turning the team extension off"

    guide, limits, remove, upgrade = (flat(read(rel)) for rel in ("docs/install.md", "docs/limits.md", REMOVE, "docs/upgrade.md"))
    by_name = guide.split("### Install by name")[1].split(" ## 2. Configure")[0]
    for words in ("- **The two lines after the bundle's wire the path guard.** The agent team's guard is a command that the coding agent's runtime runs before each tool "
                  "call: it blocks a file write outside the work in progress.",
                  "Spec Kit writes such an event into the agent's settings when an extension is added, and a bundle's install leaves that out: after `specify bundle "
                  "install` alone, `.claude/settings.json` has no hook for the guard, and Spec Kit does not say so; the kit's `doctor` does, since release 0.7.1.",
                  "Turned off and on again, the extension gets its hook, and `.specify/events.py`, which the hook calls; Spec Kit changes one list of its own beside "
                  "them, and nothing else.",
                  "After the install script the hook is there, since the script adds each extension by itself.",
                  "Seen on 2026-12-14 on Linux, with Spec Kit 1.5.0 and 1.4.3, for Claude Code."):
        assert words in by_name, f"docs/install.md, on installing by name, does not say: {words}"

    released = limits.split("## A release that installs by name")[1].split(" ## ")[0]
    for words in ("- **After a bundle's install the agent team's path guard is not wired until the extension is turned off and on, and a bundle's removal leaves its hook** "
                  "(REL-29 to REL-31).",
                  "Spec Kit 1.4.3 and 1.5.0 write an extension's events into the coding agent's settings after `specify extension add`, `remove`, `enable`, `disable` and "
                  "`update`, after `specify init`, and in `specify integration upgrade`; nothing in their code for bundles does.",
                  "So after `specify bundle install` alone the guard's hook is not in `.claude/settings.json`, and the install does not say so: it ends with 0. The "
                  "kit's `doctor` says so since release 0.7.1; in release 0.7.0 it does not look at the agent's settings.",
                  "A write outside the work in progress is then caught at hand-off and in CI, after it was made.",
                  "The install guide's two lines after the bundle's write the hook, and the removal guide's first line takes it out; without that line a bundle's removal "
                  "leaves a hook that calls a command that is gone, which ends with 0 and blocks nothing.",
                  "Seen on 2026-12-14 on Linux, with both Spec Kit releases, against release 0.7.0 on GitHub, and for Claude Code.",
                  "The install guide at the tag `v0.7.0` has no such lines, and the README that each bundle carries in that release says nothing of it; since release "
                  "0.7.1 each bundle's README has the two lines. A project that installed release 0.7.0 gets the guard by the same two lines.",
                  "`scripts/check_release.py` holds it for a release whose guide has the lines.",
                  "It is upstream's to change: a bundle's install and removal could refresh the events as an extension's do. On 2026-12-14, when this was written, nobody "
                  "had told upstream.",
                  "- **The kit can be taken out of a project again, and that was tried on new projects and on one that had worked a spec** (`docs/remove.md`, REL-19, "
                  "REL-20, REL-28)."):
        assert words in released, f"docs/limits.md, on the release that installs by name, does not say: {words}"
    assert ("is caught at hand-off and in CI, after it was made. After an install by name the guard is wired by two lines of the install guide, and not by the bundle's "
            'install ("A release that installs by name", below).') in limits, "the limits' point on the path guard does not send the reader to the lines"

    for words in ("One command removes what the bundle brought. The line before it takes out what Spec Kit wired for the agent team's path guard.",
                  "Without the first line, `specify bundle remove` leaves a hook in `.claude/settings.json` that calls the guard, and `.specify/events.py`. That hook then "
                  "runs before every tool call, finds no command and ends with 0: it blocks nothing, and it stays.",
                  "`specify integration upgrade` with the name of the project's integration takes it out afterwards. Where Spec Kit made the settings file and it was "
                  "changed since, that command stops and names `--force`: with it the hook went as well, and by Spec Kit's words it overwrites the integration's files "
                  "that were changed, so look first at what else you changed. Keys of your own in those settings stayed each time.",
                  "The hook for the path guard in `.claude/settings.json`, and `.specify/events.py`, are Spec Kit's as well: it writes them for the extension and takes them "
                  "out with it, and it keeps what else the settings hold.",
                  "- **On Linux, on 2026-12-14, on a project that had worked a spec.** Four projects with the Lite profile, set up by the install script and by name from "
                  "release 0.7.0 on GitHub, each with Spec Kit 1.5.0 and 1.4.3.",
                  "After the lines of section 1 no part was left, no file was added, and the 31 files that the project had written, or the kit had written for it, were as "
                  "they had been. A test now does the same after the install script.",
                  "- **Not tried.** A project with a long history: several specs, gates that people approved, a pipeline that ran."):
        assert words in remove, f"{REMOVE} does not say: {words}"
    assert "`specify extension disable agentic-team`, then `specify extension enable agentic-team`" in upgrade, "docs/upgrade.md does not name the two lines"

    # What the trial of 2026-12-14 put out of date: no document says that no worked project was tried.
    for rel, text in (("docs/limits.md", limits), (REMOVE, remove)):
        for gone in ("never on a project that had worked specs", "tried on new projects alone", "A project that has worked specs through the kit",
                     "every trial removed the kit from a project that had just been set up"):
            assert gone not in text, f"{rel} still says: {gone}"


# ── REL-32: the documents ───────────────────────────────────────────────────────────────

def test_AC_032_the_documents_say_how_to_see_that_the_guard_is_on_and_what_turns_it_off():
    def flat(text: str) -> str:
        return " ".join(text.split())

    call, words = the_guides_check()
    assert (call, words) == ({"tool_name": "Write", "tool_input": {"file_path": ROLES}}, [GUARD, "pre_tool_use", "60"])
    guide, limits = flat(read("docs/install.md")), flat(read("docs/limits.md"))
    check = guide.split("## 3. Check")[1].split(" ## 4. ")[0]
    for words in ("To see that the path guard is on, hand its hook a call that it has to stop. From the project's root, once `init` has run, in bash or another POSIX "
                  "shell:",
                  "Where the guard is on, the line says `agentic path guard:` and why the write is stopped, and ends with 2.",
                  "Where it ends with 0, the guard stops nothing, and there are three such cases. Before `init` has run, the guard judges nothing until the project has "
                  "its `kit.yml`. Where that Python has no PyYAML, the guard cannot load the kit and lets every call through. In both the line says nothing.",
                  "Where a hook is left of an extension that is gone (`docs/remove.md`), the line says `Event command 'speckit.agentic-team.guard' not found` if that "
                  "Python can import Spec Kit, and nothing if it cannot.",
                  "Where no hook was written, as after `specify bundle install` alone, there is no `.specify/events.py`: `python3` says that it cannot open the file, and "
                  "ends with 2 as well, so read the words.",
                  "The line is the hook's own command, as Spec Kit 1.4.3 and 1.5.0 write it for Claude Code in a project with no `.venv`; it was run on Linux on "
                  "2026-12-14, the kit's tests run it on Linux, Windows and macOS since the run of pull request 24 that day, and no coding agent's runtime has run the "
                  "hook yet."):
        assert words in check, f"docs/install.md, section 3, does not say: {words}"
    start = guide.split("## Before you start")[1].split(" ## 1. ")[0]
    assert ("The path guard's hook starts the Python that Spec Kit picks when it writes the hook: the project's `.venv` if it has one, else `python3`, else `python`. "
            "That Python needs PyYAML as well, or the guard lets every call through and says nothing. Section 3 has a line that shows whether the guard is on.") in start, \
        "docs/install.md, before the start, does not name the hook's Python"
    by_name = guide.split("### Install by name")[1].split(" ## 2. Configure")[0]
    assert ("Run by hand there, the hook stopped a write to `.specify/agentic/roles.yml`, and the kit's tests of it first ran on Windows and on macOS that day, in the "
            "run of pull request 24, and passed; no coding agent's runtime has run the guard yet (`docs/limits.md`). Section 3 has the line that shows whether it is "
            "on.") in by_name, "docs/install.md, on installing by name, does not say what the hook did by hand"

    assert ("The hook starts the Python that Spec Kit picks when it writes the hook, the project's `.venv` if it has one, else `python3`, else `python`: where that "
            "Python has no PyYAML, the guard cannot load the kit and lets every call through, and what it says of that is lost, since Spec Kit's event script passes a "
            "command's words on only when the command ends with another code than 0.") in limits, \
        "docs/limits.md, at the path guard's point, does not say what a Python without PyYAML means"
    assert "`docs/install.md`, section 3, has a line that shows whether the guard is on." in limits
    released = limits.split("## A release that installs by name")[1].split(" ## ")[0]
    assert ("Run by hand there, with a call of the Write tool as its input, the hook that the two lines write stopped a write to `.specify/agentic/roles.yml` and let "
            "one under `src/` through, and a test does the same: it first ran on Windows and on macOS that day, in the run of pull request 24, and passed. No coding "
            "agent's runtime has run it.") in released, \
        "docs/limits.md, on the release that installs by name, does not say what the hook did by hand"


# ── REL-33, REL-35: the documents ───────────────────────────────────────────────────────

def test_AC_034_the_documents_say_which_python_the_hook_starts_and_that_the_tests_ran_on_three_systems():
    def flat(text: str) -> str:
        return " ".join(text.split())

    guide, limits, adapters = (flat(read(rel)) for rel in ("docs/install.md", "docs/limits.md", "docs/adapters/agent-runtime.md"))
    check = guide.split("## 3. Check")[1].split(" ## 4. ")[0]
    for words in ("Start the line with the Python that the hook itself starts. `.claude/settings.json` has the hook's command: where that begins with another word than "
                  "`python3`, such as `.venv/bin/python` or `python`, write that word in the place of `python3`. Spec Kit picks it when it writes the hook: the "
                  "project's `.venv` if it has one, else `python3`, else `python`.",
                  "Where the hook starts the project's `.venv`, it names that Python by a path from the project's root. By Claude Code's reference a hook runs in the "
                  "folder that the agent is working in, and a hook that ends with another code than 2 does not stop the call: started from another folder, the hook "
                  "does not find that Python and ends with 127, and the write goes on. That was tried with a shell in the runtime's place.",
                  "the kit's tests run it on Linux, Windows and macOS since the run of pull request 24 that day"):
        assert words in check, f"docs/install.md, section 3, does not say: {words}"
    for words in ("Where it is the project's `.venv`, the hook names it by a path from the project's root. By Claude Code's reference a hook runs in the folder that the "
                  "agent is working in, and one that ends with another code than 2 does not stop the call: started from another folder, the hook does not find that "
                  "Python and ends with 127, and the write goes on.",
                  "Seen on 2026-12-14 on Linux, with Spec Kit 1.4.3 and 1.5.0, and with a shell in the runtime's place."):
        assert words in limits, f"docs/limits.md, at the path guard's point, does not say: {words}"
    assert ("On Claude Code the hook is there after the install script. After an install by name it takes two more lines (`docs/install.md`, \"Install by name\"). It "
            "guards only where the Python that it starts has PyYAML: `docs/install.md`, section 3, has a line that shows whether the guard is on, and `docs/limits.md` "
            "says what turns it off without a word.") in adapters, "docs/adapters/agent-runtime.md does not send the reader to the lines and to the limits"

    # What a look at Spec Kit's code put right: the hook does not always start python3.
    for rel, text in (("docs/install.md", guide), ("docs/limits.md", limits)):
        for gone in ("starts `python3`, as Spec Kit writes it", "with the `python3` that your coding agent's runtime finds", "Where that `python3` has no PyYAML",
                     "if that `python3` can import Spec Kit"):
            assert gone not in text, f"{rel} still says: {gone}"


# ── REL-36, REL-38, REL-39: the documents ───────────────────────────────────────────────

def test_AC_039_the_documents_say_what_spec_kit_writes_for_github_copilot_and_what_a_bundles_update_leaves():
    def flat(text: str) -> str:
        return " ".join(text.split())

    adapters, guide, limits, remove, upgrade = (flat(read(rel)) for rel in ("docs/adapters/agent-runtime.md", "docs/install.md", "docs/limits.md", REMOVE, "docs/upgrade.md"))
    for words in ("| GitHub Copilot custom agents | `.github/agents/<id>.agent.md` | Enforced by the runtime: the profile's `tools` list | By the same event script, where "
                  "Spec Kit has written its `preToolUse` hook into `.github/hooks/speckit.json`: for the files that only people and kit commands write and for the paths "
                  "of the work in progress. Per agent since release 0.7.1, which reads an agent's name as GitHub's reference says Copilot gives it; release 0.7.0 reads "
                  "it as Claude Code gives it alone. Copilot has not run it |",
                  "For GitHub Copilot, Spec Kit 1.4.3 and 1.5.0 write the same event as a `preToolUse` hook into `.github/hooks/speckit.json`, with `python3` for bash "
                  "and `python` for PowerShell, and the same lines of the install guide write it after an install by name.",
                  "By GitHub's hooks reference Copilot's CLI and its cloud agent run such hooks, and by VS Code's documentation Copilot in VS Code does, as a preview.",
                  "By GitHub's reference Copilot denies a call when the hook ends with 2, and also when it ends with any other code but 0; with 0 and nothing printed "
                  "the call goes on. So under Copilot a hook whose Python is missing stops every tool call, where under Claude Code it stops none.",
                  "Run by hand with a call shaped as Copilot's, the hook stopped a write to `.specify/agentic/roles.yml` and let one under `src/` through. Copilot itself "
                  "has not run it.",
                  "Three things fell short of that in release 0.7.0, and release 0.7.1 mends them (`docs/limits.md`). The note that `CK-AGENT-SPEC` and `team list` "
                  "print for this runtime read \"not enforced by the runtime\". The guard read an agent's name under Claude Code's key and not under Copilot's, "
                  "so there no agent was held to its own write paths. And where the guard itself failed, it stopped Claude Code's write and let Copilot's through."):
        assert words in adapters, f"docs/adapters/agent-runtime.md does not say: {words}"
    assert "| Not enforced by the runtime |" not in adapters, "Spec Kit writes a hook for GitHub Copilot that starts the guard"
    assert "wait for the next release" not in adapters + limits, "release 0.7.1 mends the three things"

    start = guide.split("## Before you start")[1].split(" ## 1. ")[0]
    assert ("Section 3 has a line that shows whether the guard is on. For GitHub Copilot the hook starts `python3` in bash and `python` in PowerShell, whatever the "
            "project has. Have that Python on the path before you install: by GitHub's reference Copilot refuses every tool call while the hook's Python is "
            "missing.") in start, "docs/install.md, before the start, does not name the Pythons of Copilot's hook"
    by_name = guide.split("### Install by name")[1].split(" ## 2. Configure")[0]
    assert ("Section 3 has the line that shows whether it is on. For GitHub Copilot the same holds, with the hook in `.github/hooks/speckit.json`: seen later that day "
            "on Linux, with both Spec Kit releases.") in by_name, "docs/install.md, on installing by name, does not name Copilot's hook file"
    check = guide.split("## 3. Check")[1].split(" ## 4. ")[0]
    for words in ("For GitHub Copilot the hook's command is in `.github/hooks/speckit.json`: its `bash` command is this line's, with `python3`, and its `powershell` "
                  "command starts `python`.",
                  "Under GitHub Copilot one thing differs, by GitHub's reference: a hook that ends with any other code than 0 refuses the call. A hook that cannot "
                  "start, for want of its Python or because it is started in another folder than the project's root, would then refuse every tool call "
                  "(`docs/limits.md`)."):
        assert words in check, f"docs/install.md, section 3, does not say: {words}"

    for words in ("Keys of your own in those settings stayed each time. For GitHub Copilot the hook is in `.github/hooks/speckit.json`, and the same holds: the first "
                  "line takes it out, and a bundle's removal leaves it.",
                  "A hook needs `.specify/events.py`. Where `.specify/` is deleted by hand and a hook is left, the hook cannot open that script and ends with 2, which "
                  "Claude Code and Copilot both take for a refusal, by their references: every tool call is then refused.",
                  "Take the hook out first, with the line above, or delete it with the folder: the entry in `.claude/settings.json` that names "
                  "`speckit.agentic-team.guard`, or the file `.github/hooks/speckit.json`."):
        assert words in remove, f"{REMOVE} does not say: {words}"

    for words in ("with a shell in the runtime's place. The kit's test of it ran on Windows and on macOS that day, in the run of pull request 25, and passed.",
                  "For GitHub Copilot, Spec Kit writes the guard as a `preToolUse` hook into `.github/hooks/speckit.json`, which starts `python3` in bash and `python` "
                  "in PowerShell, whatever the project has.",
                  "By GitHub's hooks reference Copilot's CLI and its cloud agent run such hooks, and by VS Code's documentation Copilot in VS Code does, as a preview.",
                  "By GitHub's reference a hook that ends with 2 refuses the call there, and so does one that ends with any other code but 0: where the hook cannot "
                  "start, for want of that Python or because it is started in another folder than the project's root, every tool call is refused, where Claude Code "
                  "lets every call through.",
                  "A Python without PyYAML ends with 0 there too, and the guard is off without a word.",
                  "By the same documents Copilot's CLI and VS Code also read the hooks of a repository's `.claude/settings.json`, where Spec Kit writes the guard for "
                  "Claude Code; that hook names the project through the variable `CLAUDE_PROJECT_DIR`, and started by hand without it, it could not open its script "
                  "and ended with 2. Whether Copilot sets that variable was not found.",
                  "Three things fell short under Copilot in release 0.7.0, and release 0.7.1 mends them: the note that `CK-AGENT-SPEC` and `team list` print for it "
                  "read \"not enforced by the runtime\"; the guard read an agent's name under Claude Code's key and not under Copilot's, so no agent was held to its "
                  "own write paths there; and where the guard itself failed, it stopped Claude Code's write and let Copilot's through. A project keeps all three until "
                  "it has the newer release (`docs/upgrade.md`).",
                  "All of this was run by hand on 2026-12-14 on Linux, with calls shaped as Copilot's, or read in those documents; Copilot has run none of it.",
                  "and for Claude Code. Later that day the same was seen for GitHub Copilot, against a stand-in for GitHub: there the hook is in "
                  "`.github/hooks/speckit.json`. And a bundle's update was tried against the stand-in: it leaves the hook as it was, wired or not. No other integration "
                  "was tried."):
        assert words in limits, f"docs/limits.md does not say: {words}"
    assert ("A bundle's update leaves the agent's events as they were. Where the two lines of the install guide had wired the path guard, it stays wired, and the hook "
            "starts the newer guard. Where they never ran, they are still needed: `specify extension disable agentic-team`, then `specify extension enable agentic-team` "
            "(`docs/install.md`, \"Install by name\"). Tried on 2026-12-14 on Linux against a stand-in for GitHub, with Spec Kit 1.5.0 and 1.4.3, from one release to a "
            "newer one; a test does the same. A release that changed which events an extension asks for would need the two lines once more, and none "
            "has.") in upgrade, "docs/upgrade.md does not say what a bundle's update leaves"

    # What the trials of that day put out of date.
    for rel, text, gone in (("docs/limits.md", limits, "no other integration was tried, and an update of a bundle was not"),
                            ("docs/upgrade.md", upgrade, "turn the team extension off and on once more"),
                            ("docs/upgrade.md", upgrade, "leaves the agent's events as they were (`docs/install.md`, \"Install by name\"). That was not tried."),
                            ("docs/install.md", guide, "for Claude Code alone")):
        assert gone not in text, f"{rel} still says: {gone}"


# ── REL-41, REL-42, REL-43: the documents ───────────────────────────────────────────────

def test_AC_041_the_guide_has_the_line_for_powershell_and_the_limits_say_what_powershell_does_with_the_guards_exit_code():
    def flat(text: str) -> str:
        return " ".join(text.split())

    # One line for each shell, and they hand the event script the same call and the same words.
    (_, bashs_python, bashs_call, bashs_words), (line, powershells_python, call, words) = the_guides_checks()
    assert (call, words) == (bashs_call, bashs_words), "the line for PowerShell hands the hook what the line for bash hands it"
    assert (bashs_python, powershells_python) == ("python3", "python"), "the Pythons that Spec Kit writes for bash and for PowerShell"
    guide = read("docs/install.md")
    assert f"In PowerShell, on Windows:\n```powershell\n{line}\n```\n" in guide, "the line for PowerShell stands in a block of its own"

    check = flat(guide.split("## 3. Check")[1].split("\n## 4. ")[0])
    for words in ("would then refuse every tool call (`docs/limits.md`). The line for PowerShell starts Python itself, so it prints 2 where the guard is on. A hook's "
                  "command that PowerShell starts with `-Command` gives 1 back in that case.",
                  "(`docs/limits.md`). When this was written, on 2026-12-14, the line for PowerShell had been run nowhere; a test of the kit runs it on Windows, "
                  "and the pipeline's page on GitHub has the runs since."):
        assert words in check, f"docs/install.md, section 3, does not say: {words}"

    limits = flat(read("docs/limits.md"))
    for words in ("Copilot has run none of it. The kit's tests of it ran on Windows and on macOS that day as well, in the run of pull request 26, and passed.",
                  "On Windows the hook's `powershell` command is the one that runs.",
                  "Where PowerShell is started with `-Command`, a program's exit code other than 0 or 1 comes back as 1, by Microsoft's documentation of both "
                  "PowerShells: the guard's 2 would reach the runtime as 1. By GitHub's reference that refuses the call as well.",
                  "On a person's own Windows machine, on 2026-12-14, with Windows PowerShell 5.1 and no file of the kit: `python` was Python 3.12 with PyYAML, a "
                  "program that PowerShell started received what was piped to PowerShell, and a program's 2 came back as 1.",
                  "A test now starts the hook's command under each PowerShell that a Windows has, and holds each to that 1. When this was written it had run "
                  "nowhere, for want of a PowerShell where it was written; the pipeline's page on GitHub has the runs since."):
        assert words in limits, f"docs/limits.md does not say: {words}"


def test_AC_042_the_documents_say_what_vs_codes_local_harness_does_with_a_hook_that_ends_with_1():
    def flat(text: str) -> str:
        return " ".join(text.split())

    # The limits: after what GitHub's reference does with a 1, and before what the person's machine showed.
    limits = flat(read("docs/limits.md"))
    harnesses = ("By GitHub's reference that refuses the call as well. VS Code's documentation, read on 2026-12-14, tells apart the harnesses that run an agent "
                 "there. For its Copilot harness it points to GitHub's reference. Its Local harness, which it calls deprecated and to be removed by February 2027, "
                 "stops a call where a hook ends with 2, and where a hook ends with any other code but 0 it warns and goes on: there a refusal that arrives as 1 would "
                 "not stop the write, and a hook whose Python is missing would stop no call. How either harness starts the hook's command on Windows is in none "
                 "of these documents, and no session in VS Code has run the hook. On a person's own Windows machine, on 2026-12-14,")
    assert harnesses in limits, f"docs/limits.md does not say: {harnesses}"

    # The document on agent runtimes: in short, after what it says of Copilot, with the way to the limits.
    runtimes = flat(read("docs/adapters/agent-runtime.md"))
    in_short = ("So under Copilot a hook whose Python is missing stops every tool call, where under Claude Code it stops none. Run by hand with a call shaped as "
                "Copilot's, the hook stopped a write to `.specify/agentic/roles.yml` and let one under `src/` through. Copilot itself has not run it. VS Code's "
                "documentation, read on 2026-12-14, tells its harnesses apart. For the Copilot harness it points to GitHub's reference. The Local harness, which "
                "it calls deprecated, stops a call for a hook that ends with 2 and only warns for any other code but 0, so what is said here of any other code "
                "does not hold under it (`docs/limits.md`). Three things fell short of that in release 0.7.0,")
    assert in_short in runtimes, f"docs/adapters/agent-runtime.md does not say: {in_short}"

    # The install guide, section 3: after the 1 that -Command gives back.
    check = flat(read("docs/install.md").split("## 3. Check")[1].split("\n## 4. ")[0])
    what_follows = ("gives 1 back in that case. By GitHub's reference Copilot refuses the call for a 1 as well; a runtime that stops a call for 2 alone, as VS "
                    "Code's documentation says of its Local harness, would let the write go on (`docs/limits.md`). When this was written, on 2026-12-14,")
    assert what_follows in check, f"docs/install.md, section 3, does not say: {what_follows}"
