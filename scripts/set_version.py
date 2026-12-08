#!/usr/bin/env python3
"""Give every part of the kit one version, or check that the parts carry one (REL-7, docs/design/release-by-name.md).

    python scripts/set_version.py 0.7.0      write the version into every place that holds one
    python scripts/set_version.py --check    0 when every place says the same; 1, and the places, when they differ

The places: the manifest of each extension, preset, workflow, step and bundle; the version each bundle pins for a
part; the version one extension of the kit requires of another, kept as "that version or later"; and `__version__`
in each Python package. They are found by pattern and changed where they stand, so a manifest keeps its comments
and its layout. tests/test_release_by_name.py reads the same files as YAML and fails when a pattern misses a place.

A release is built only while `--check` passes (scripts/build_release.py). Uses the standard library alone.
"""
import argparse
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
THREE_NUMBERS = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
HELD = r'"?([^"\s]+)"?[ \t]*$'   # a version as a manifest writes it, in quotes or bare


def under(key: str) -> str:
    """The pattern of the version that stands under `key:` at the left margin of a manifest."""
    return rf"(?m)^{key}:\n(?:  .*\n)*?  version: {HELD}"


OF_A_PART = rf'(?m)^    - id: "?agentic[a-z-]*"?\n      version: {HELD}'             # a part a bundle lists
OF_A_NEEDED = rf'(?m)^    - id: "?agentic[a-z-]*"?\n      version: "?>=([^"\s]+)"?[ \t]*$'   # an extension another one requires
# (the files, the pattern whose one group is the version, what that place is, whether every file must have it)
PLACES = (
    ("extensions/*/extension.yml", under("extension"), "the extension's version", True),
    ("extensions/*/extension.yml", OF_A_NEEDED, "an extension it requires", False),
    ("presets/*/preset.yml", under("preset"), "the preset's version", True),
    ("workflows/*/workflow.yml", under("workflow"), "the workflow's version", True),
    ("steps/*/step.yml", under("step"), "the step's version", True),
    ("bundles/*/bundle.yml", under("bundle"), "the bundle's version", True),
    ("bundles/*/bundle.yml", OF_A_PART, "a part it lists", True),
    ("extensions/*/scripts/*/__init__.py", r'(?m)^__version__ = "([^"]+)"', "the package's version", False),
)


def places(kit: Path) -> list[tuple[Path, str, str, str]]:
    """(file, its pattern, what the place is, the version it holds) for every place under `kit`."""
    found = []
    for files, pattern, what, in_every_file in PLACES:
        for path in sorted(kit.glob(files), key=lambda p: p.relative_to(kit).as_posix()):
            held = re.findall(pattern, path.read_text(encoding="utf-8"))
            if in_every_file and not held:
                raise SystemExit(f"{path.relative_to(kit).as_posix()}: {what} is not where this script looks for it")
            found += [(path, pattern, what, version) for version in held]
    return found


def check(kit: Path = KIT) -> tuple[str, list[str]]:
    """The one version the parts carry, or "" when they differ; and the lines that say so."""
    found = places(kit)
    by_version: dict[str, list[str]] = {}
    for path, _, what, version in found:
        by_version.setdefault(version, []).append(f"{path.relative_to(kit).as_posix()}: {what}")
    files = len({path for path, _, _, _ in found})
    if len(by_version) == 1 and THREE_NUMBERS.fullmatch(next(iter(by_version))):
        return next(iter(by_version)), [f"agentic-spec-kit {next(iter(by_version))}: {len(found)} places in {files} files"]
    lines = ["The parts of the kit do not carry one version:"]
    most = max(by_version, key=lambda version: len(by_version[version]))
    for version in sorted(by_version, key=lambda version: -len(by_version[version])):
        lines.append(f"  {version}: {len(by_version[version])} places")
        lines += [f"    {place}" for place in by_version[version]] if version != most or len(by_version) == 1 else []
    return "", lines


def write(version: str, kit: Path = KIT) -> tuple[int, int]:
    """Write `version` into every place under `kit`: how many places, in how many files."""
    patterns: dict[Path, list[str]] = {}
    for path, pattern, _, _ in places(kit):
        if pattern not in patterns.setdefault(path, []):
            patterns[path].append(pattern)
    count = 0
    for path, wanted in patterns.items():
        text = path.read_text(encoding="utf-8")
        for pattern in wanted:
            text, changed = re.subn(pattern, lambda found: found.group(0)[:found.start(1) - found.start(0)] + version
                                    + found.group(0)[found.end(1) - found.start(0):], text)
            count += changed
        path.write_text(text, encoding="utf-8", newline="\n")
    return count, len(patterns)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", nargs="?", help="three numbers, as in 0.7.0")
    parser.add_argument("--check", action="store_true", help="change nothing; say whether every part carries one version")
    args = parser.parse_args(argv)
    if args.check == (args.version is not None):
        parser.error("give a version to write, or --check, and not both")
    if args.check:
        version, lines = check()
        print("\n".join(lines))
        return 0 if version else 1
    if not THREE_NUMBERS.fullmatch(args.version):
        parser.error(f"`{args.version}` is not a version of three numbers, as in 0.7.0")
    count, files = write(args.version)
    print(f"{count} places in {files} files now say {args.version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
