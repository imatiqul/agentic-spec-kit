#!/usr/bin/env python3
"""Build what a release of the kit publishes (REL-9, REL-10 and REL-50, docs/design/release-by-name.md).

    python scripts/build_release.py --out dist
    python scripts/build_release.py --out dist --base https://127.0.0.1:8443/owner/name     for a stand-in host

Into the folder, which must be new or empty:

    extension-<id>-<version>.zip    each extension's files, extension.yml at the root
    preset-<id>-<version>.zip       each preset's files, preset.yml at the root
    workflow-<id>-<version>.yml     each workflow's workflow.yml
    step-<id>-<version>-step.yml, step-<id>-<version>-init.py     the step's step.yml and __init__.py
    bundle-<id>-<version>.zip       each bundle's bundle.yml and README.md
    <id>-<version>.zip              the same bytes under the name `specify bundle build` gives, which upstream's guide for a listing asks for
    extensions.json, presets.json, workflows.json, steps.json, bundles.json     the catalogs Spec Kit reads
    SHA256SUMS                      every other file with its SHA-256, as `sha256sum --check` reads it

A file's name has letters, digits, periods and hyphens and nothing else: GitHub renames a file attached to a release
when its name has other characters, and does not say which. So the step's __init__.py is attached as ...-init.py;
Spec Kit stores what it fetches under the two names it knows, whatever the addresses are called.

The same files give the same bytes, whenever and wherever this runs: an archive is stored and not compressed, its
entries stand in one order and carry one date and one mode, and nothing holds the time of the build. Files that
Python or a file manager leaves beside a part are no part of it.

A catalog gives the address a file will have once the release is published on GitHub:
<repository>/releases/download/v<version>/<file>. Nothing is built while the parts carry more than one version
(scripts/set_version.py). This script publishes nothing; .github/workflows/release.yml does, as a draft, when a tag is
pushed. Needs PyYAML, as the kit does.
"""
import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import set_version  # noqa: E402  (the kit's one version, and whether every part carries it)

KIT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/imatiqul/agentic-spec-kit"
LICENSE = "MIT"                         # the kit's, for a part whose manifest names none
ONE_DATE = (1980, 1, 1, 0, 0, 0)        # the first day the zip format can write
KINDS = ("extensions", "presets", "workflows", "steps", "bundles")


def files_of(folder: Path) -> list[tuple[str, Path]]:
    """A part's files, each with its path in the part, in one order on every system."""
    found = [(path.relative_to(folder).as_posix(), path) for path in folder.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and path.name != ".DS_Store"]
    return sorted(found)


def packed(files: list[tuple[str, bytes]]) -> bytes:
    """A zip of these files, stored, each with the one date and the mode of a plain file."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive_file:
        for name, data in files:
            info = zipfile.ZipInfo(name, ONE_DATE)
            info.create_system = 3              # as written on Unix, wherever this runs
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_STORED
            archive_file.writestr(info, data)
    return buffer.getvalue()


def archive(folder: Path, target: Path) -> None:
    """Write the files of `folder` to `target` as a zip that is the same bytes whenever it is made."""
    target.write_bytes(packed([(name, path.read_bytes()) for name, path in files_of(folder)]))


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def release(kit: Path, base: str) -> dict[str, bytes]:
    """Every file of a release of `kit`, by its name; `base` is the repository's address on the host that will serve it."""
    version, lines = set_version.check(kit)
    if not version:
        raise SystemExit("\n".join(lines))
    at, files, catalogs = f"{base}/releases/download/v{version}", {}, {kind: {} for kind in KINDS}

    def add(name: str, data: bytes) -> tuple[str, str]:
        """Keep one file of the release: its address and its SHA-256."""
        files[name] = data
        return f"{at}/{name}", hashlib.sha256(data).hexdigest()

    def manifests(folder: str, file: str):
        return [(path.parent, load(path)) for path in sorted(kit.glob(f"{folder}/*/{file}"))]

    for folder, manifest in manifests("extensions", "extension.yml"):
        part, provides = manifest["extension"], manifest.get("provides") or {}
        address, digest = add(f"extension-{part['id']}-{version}.zip", packed([(name, path.read_bytes()) for name, path in files_of(folder)]))
        catalogs["extensions"][part["id"]] = {
            "name": part["name"], "id": part["id"], "version": version, "description": part["description"], "author": part["author"],
            "repository": REPOSITORY, "license": part.get("license") or LICENSE, "download_url": address, "sha256": digest,
            "requires": manifest.get("requires") or {},
            "provides": {"commands": len(provides.get("commands") or []), "hooks": len(manifest.get("hooks") or {})},
            "tags": manifest.get("tags") or [], "verified": False}
    for folder, manifest in manifests("presets", "preset.yml"):
        part, provides = manifest["preset"], manifest.get("provides") or {}
        address, digest = add(f"preset-{part['id']}-{version}.zip", packed([(name, path.read_bytes()) for name, path in files_of(folder)]))
        catalogs["presets"][part["id"]] = {
            "name": part["name"], "id": part["id"], "version": version, "description": part["description"], "author": part["author"],
            "repository": REPOSITORY, "license": part.get("license") or LICENSE, "download_url": address, "sha256": digest,
            "requires": manifest.get("requires") or {},
            "provides": {"templates": len(provides.get("templates") or []), "commands": len(provides.get("commands") or [])},
            "tags": manifest.get("tags") or []}
    for folder, manifest in manifests("workflows", "workflow.yml"):
        part = manifest["workflow"]
        address, digest = add(f"workflow-{part['id']}-{version}.yml", (folder / "workflow.yml").read_bytes())
        catalogs["workflows"][part["id"]] = {
            "id": part["id"], "name": part["name"], "description": part["description"], "author": part["author"], "version": version,
            "url": address, "sha256": digest, "repository": REPOSITORY, "license": part.get("license") or LICENSE,
            "requires": manifest.get("requires") or {}, "tags": manifest.get("tags") or []}
    for folder, manifest in manifests("steps", "step.yml"):
        part = manifest["step"]
        name = part["type_key"]
        step_at, step_digest = add(f"step-{name}-{version}-step.yml", (folder / "step.yml").read_bytes())
        init_at, init_digest = add(f"step-{name}-{version}-init.py", (folder / "__init__.py").read_bytes())
        catalogs["steps"][name] = {
            "id": name, "name": part["name"], "description": part["description"], "author": part["author"], "version": version,
            "repository": REPOSITORY, "step_yml_url": step_at, "init_url": init_at,
            "sha256": {"step.yml": step_digest, "__init__.py": init_digest}, "license": part.get("license") or LICENSE}
    for folder, manifest in manifests("bundles", "bundle.yml"):
        part, provides = manifest["bundle"], manifest.get("provides") or {}
        both = packed([(name, (folder / name).read_bytes()) for name in ("README.md", "bundle.yml")])
        address, digest = add(f"bundle-{part['id']}-{version}.zip", both)   # the name the kit's own catalog gives
        add(f"{part['id']}-{version}.zip", both)                           # and upstream's name for a bundle's file (REL-50)
        catalogs["bundles"][part["id"]] = {
            "name": part["name"], "id": part["id"], "version": version, "role": part["role"], "description": part["description"],
            "author": part["author"], "license": part.get("license") or LICENSE, "download_url": address, "sha256": digest,
            "repository": REPOSITORY, "requires": {"speckit_version": manifest["requires"]["speckit_version"]},
            "provides": {kind: len(provides.get(kind) or []) for kind in ("extensions", "presets", "steps", "workflows")},
            "tags": manifest.get("tags") or [], "verified": False}

    for kind in KINDS:   # no date in a catalog: it would make two builds of the same files differ
        body = {"schema_version": "1.0", "catalog_url": f"{base}/releases/latest/download/{kind}.json",
                kind: dict(sorted(catalogs[kind].items()))}
        files[f"{kind}.json"] = (json.dumps(body, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files)).encode("utf-8")
    return files


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="the folder to build into; new, or empty")
    parser.add_argument("--base", default=REPOSITORY, help="the repository's address on the host that serves the release "
                        f"(default: {REPOSITORY}); another one is for a stand-in host")
    args = parser.parse_args(argv)
    out, base = Path(args.out), args.base.rstrip("/")
    if not base.startswith("https://"):
        parser.error("--base is an https:// address: Spec Kit reads a catalog from no other kind")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error(f"{out} is not empty: a release is built into a folder of its own")
    files = release(KIT, base)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (out / name).write_bytes(data)
    version = set_version.check(KIT)[0]
    print(f"agentic-spec-kit {version}: {len(files)} files in {out}, for {base}/releases/download/v{version}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
