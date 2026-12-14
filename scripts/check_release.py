#!/usr/bin/env python3
"""Try a published release of the kit where it is published.

For each profile: a new Spec Kit project, the five catalog lines of the install guide as they are written, the
bundle installed by its name, every installed file held to the kit's, the installed kit asked for its version and
set up, and the bundle removed again. For Lite also what the guide adds by name beside a bundle, the MCP server:
added, held to the kit's and removed.

    python scripts/check_release.py                       the newest release on GitHub, held to this checkout
    python scripts/check_release.py --kit <folder>        held to another checkout of the kit: the release's tag
    python scripts/check_release.py --repository <url>    another host in GitHub's place: the tests' stand-in
    python scripts/check_release.py --profile lite        one profile; give it again for a second

It needs Spec Kit (`specify`) on the PATH, and PyYAML. It ends with 0 when everything was as it should be, with 1
when something was not, and with 2 when it could not start: no Spec Kit, or the newest release there is not this
kit's version. `.github/workflows/release-check.yml` runs it on Linux, Windows and macOS when a release is
published (docs/design/release-by-name.md, REL-21 and REL-22).

A line that GitHub refuses for its limit on requests without a sign-in runs once more, at once (REL-24). For a file
of a release Spec Kit asks GitHub's API twice, and GitHub answers 60 such requests an hour for one address. Refused
at the first of the two, Spec Kit takes the file from its own address; refused at the second, it stops. Right after
that refusal every first request is refused, so the same line then installs. The script says under the line that it
ran twice, and again at its end. A line that fails at the second try too has failed.

Spec Kit writes an extension's events into the coding agent's settings when the extension is added, and a bundle's
install leaves that out: the agent team's path guard is then not wired (REL-30). The install guide gives two lines
that turn the extension off and on again. Where the guide of the kit has them, the script runs them and finds each
command that the profile's extensions ask to be run on an event in the agent's settings; before the bundle's removal
it turns those extensions off, as the removal guide says, and afterwards finds none of the commands there. Where the
guide has no such lines, as at the tag v0.7.0, it says that this is not held.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import yaml

GITHUB = "https://github.com/imatiqul/agentic-spec-kit"
PROFILES = ("lite", "standard", "regulated")
PACKS = {"regulated": "hipaa"}   # the pack that the Regulated bundle brings, as `init` is told of it
WINDOWS = os.name == "nt"
LIMIT = "rate limit exceeded"   # GitHub's words when it has answered an address as often as it does in an hour without a sign-in
REFUSED = "GitHub refused the first try for its limit on requests without a sign-in"
SETTINGS = Path(".claude") / "settings.json"   # where Spec Kit writes an event for Claude Code, which the script's projects are set up for
DISPATCHER = Path(".specify") / "events.py"    # the script that those settings call, with the command's name


def run(words, cwd):
    return subprocess.run([str(word) for word in words], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace")


def refused_for_the_limit(done) -> bool:
    """Whether a line ended with GitHub's refusal for its limit on requests, wherever Spec Kit's console broke the words."""
    return done.returncode != 0 and LIMIT.replace(" ", "") in "".join(((done.stdout or "") + (done.stderr or "")).split())


def fetch(words, cwd) -> tuple:
    """Run a line that fetches from the release. When GitHub refuses it for its limit, run it once more, and no more:
    the line's result, and the refused first try's where there was one (REL-24)."""
    done = run(words, cwd)
    return (run(words, cwd), done) if refused_for_the_limit(done) else (done, None)


def said(done) -> str:
    lines = (done.stdout or "").strip().splitlines()[-6:] + (done.stderr or "").strip().splitlines()[-6:]
    return f"exit {done.returncode}: " + " | ".join(line.strip()[:200] for line in lines if line.strip())


def after_a_refusal(what: str, done) -> tuple:
    """How to say the second try of a line that GitHub refused once: whether it passed, the line, and what stands under it."""
    if done.returncode == 0:
        return True, what, [f"at the second try: {REFUSED}"]
    return False, what, [f"{what}: {REFUSED}, which says nothing of the release, and the second try: {said(done)}"]


def kit_version(kit: Path) -> str:
    """The version the kit's core package gives."""
    text = (kit / "extensions" / "agentic" / "scripts" / "agentic_kit" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'^__version__ = "([^"]+)"', text, re.M).group(1)


def guide_lines(kit: Path) -> list:
    """The `specify` lines of the install guide's section on installing by name, word for word."""
    section = re.search(r"^### Install by name\n(.*?)(?=^#{2,3} )", (kit / "docs" / "install.md").read_text(encoding="utf-8"), re.S | re.M)
    return [shlex.split(line.split("  #")[0]) for line in section.group(1).splitlines() if line.startswith("specify ")] if section else []


def files_of(folder: Path) -> dict:
    """A part's files by their path in it, without what Python or a file manager leaves beside them."""
    return {path.relative_to(folder).as_posix(): path for path in sorted(folder.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and path.name != ".DS_Store"}


def parts_of(kit: Path, profile: str) -> list:
    """What the profile's bundle installs, as its manifest lists it: (where in a project, where in the kit, whether a workflow)."""
    provides = yaml.safe_load((kit / "bundles" / profile / "bundle.yml").read_text(encoding="utf-8"))["provides"]
    return ([(f".specify/extensions/{item['id']}", f"extensions/{item['id']}", False) for item in provides.get("extensions", [])]
            + [(f".specify/presets/{item['id']}", f"presets/{item['id']}", False) for item in provides.get("presets", [])]
            + [(f".specify/workflows/{item['id']}", f"workflows/{item['id']}", True) for item in provides.get("workflows", [])]
            + [(f".specify/workflows/steps/{item['id']}", f"steps/{item['id']}", False) for item in provides.get("steps", [])])


def events_of(kit: Path, profile: str) -> list:
    """The commands that the extensions of the profile's bundle ask the agent's runtime to run on an event, by their manifests."""
    commands = set()
    for item in yaml.safe_load((kit / "bundles" / profile / "bundle.yml").read_text(encoding="utf-8"))["provides"].get("extensions", []):
        manifest = yaml.safe_load((kit / "extensions" / item["id"] / "extension.yml").read_text(encoding="utf-8")) or {}
        commands |= {event["command"] for event in (manifest.get("events") or {}).values() if isinstance(event, dict) and event.get("command")}
    return sorted(commands)


def named_in_settings(project: Path, commands: list) -> list:
    """Which of those commands the agent's settings in the project name."""
    settings = project / SETTINGS
    text = settings.read_text(encoding="utf-8") if settings.is_file() else ""
    return [command for command in commands if command in text]


def wired(project: Path, commands: list) -> list:
    """Which of those commands the agent's runtime would run: the settings name them, and the script they call is there."""
    return named_in_settings(project, commands) if (project / DISPATCHER).is_file() else []


def not_the_kits(project: Path, kit: Path, pairs: list) -> list:
    """Each file that is not, in the project, what the kit has: missing, added or changed. On Windows a workflow's file
    may have each line end as CR LF: Spec Kit writes a workflow that it gets from a catalog as text there (REL-15)."""
    found = []
    for installed, part, workflow in pairs:
        there, here = files_of(project / installed), files_of(kit / part)
        for rel in sorted(set(there) | set(here)):
            name = f"{installed}/{rel}"
            if rel not in there:
                found.append(f"{name}: not installed")
            elif rel not in here:
                found.append(f"{name}: no file of the kit's")
            else:
                is_there, kits = there[rel].read_bytes(), here[rel].read_bytes()
                if is_there != kits and not (workflow and WINDOWS and is_there == kits.replace(b"\n", b"\r\n")):
                    found.append(f"{name}: {len(is_there)} bytes, and the kit's has {len(kits)}")
    return found


def newest_there(repository: str) -> dict:
    """The bundles of the newest release there, by id, each with its version: what that release's bundle catalog says."""
    with urllib.request.urlopen(f"{repository}/releases/latest/download/bundles.json", timeout=60) as answer:
        return {name: str(entry.get("version")) for name, entry in json.load(answer).get("bundles", {}).items()}


def try_profile(profile: str, kit: Path, repository: str, work: Path) -> tuple:
    """The steps for one profile, each said as it ends: what was not as it should be, and the lines that ran twice."""
    wrong, twice = [], []

    def say(good: bool, what: str, more: list) -> bool:
        print(f"  {'ok  ' if good else 'FAIL'} {what}" + "".join(f"\n       {line}" for line in more[:20]), flush=True)
        if not good:
            wrong.extend(f"{profile}: {line}" for line in (more or [what]))
        return good

    def step(what: str, done, fine=None) -> bool:
        good = done.returncode == 0 if fine is None else fine
        return say(good, what, [] if good else [f"{what}: {said(done)}"])

    folder = work / profile
    folder.mkdir(parents=True)
    if not step("a new Spec Kit project", run(["specify", "init", "shop", "--integration", "claude", "--non-interactive", "--ignore-agent-tools"], folder)):
        return wrong, twice
    project = folder / "shop"

    def fetched(words: list) -> bool:
        """A step that fetches from the release: run once more when GitHub refused it for its limit, and said so (REL-24)."""
        what = " ".join(words)
        done, refused = fetch(words, project)
        if refused is None:
            return step(what, done)
        twice.append(f"{profile}: {what}")
        return say(*after_a_refusal(what, done))

    lines = guide_lines(kit)
    catalogs = [line for line in lines if "catalog" in line and "add" in line]
    if not say(len(catalogs) == 5, "the install guide gives five catalog lines", [] if len(catalogs) == 5 else [f"the install guide gives {len(catalogs)} catalog lines"]):
        return wrong, twice
    for line in catalogs:
        if not step("specify " + " ".join(line[1:line.index("add") + 1]), run([word.replace(GITHUB, repository) for word in line], project)):
            return wrong, twice
    if not fetched(["specify", "bundle", "install", f"agentic-{profile}"]):
        return wrong, twice
    pairs = parts_of(kit, profile)
    differ = not_the_kits(project, kit, pairs)
    say(not differ, f"{len(pairs)} parts, file for file the kit's", differ)

    # REL-30: a bundle's install wires no event; the guide's lines that turn an extension off and on again do.
    events = events_of(kit, profile)
    toggles = [line for line in lines if line[:2] == ["specify", "extension"] and len(line) == 4 and line[2] in ("disable", "enable")]
    held = bool(events and toggles)
    if held:
        for line in toggles:
            step(" ".join(line), run(line, project))
        missing = [command for command in events if command not in wired(project, events)]
        say(not missing, f"wired into the agent's settings: {', '.join(events)}", [f"not wired into the agent's settings: {command}" for command in missing])
    elif events:
        print("  note the install guide of this version has no lines that wire an extension's events into the agent's settings, so that is not held", flush=True)

    program = project / ".specify" / "extensions" / "agentic" / "scripts" / "agentic.py"
    version = kit_version(kit)
    done = run([sys.executable, program, "--version"], project)
    step(f"the installed kit says agentic-spec-kit {version}", done, done.returncode == 0 and done.stdout.strip() == f"agentic-spec-kit {version}")
    pack = ["--pack", PACKS[profile]] if profile in PACKS else []
    step("the installed kit's init", run([sys.executable, program, "init", "--profile", profile, "--repository", "owner/name", *pack], project))

    if profile == "lite":   # what the guide adds by name beside a bundle, and no bundle brings: the MCP server
        for name in [line[3] for line in lines if line[:3] == ["specify", "extension", "add"] and len(line) == 4]:
            beside = [(f".specify/extensions/{name}", f"extensions/{name}", False)]
            if fetched(["specify", "extension", "add", name]):
                differ = not_the_kits(project, kit, beside)
                say(not differ, f"{name}, file for file the kit's", differ)
                step(f"specify extension remove {name} --force", run(["specify", "extension", "remove", name, "--force"], project))
                pairs = pairs + beside

    if held:   # the removal guide's first line: turned off, an extension's events leave the agent's settings, where a bundle's removal leaves them
        for name in dict.fromkeys(line[3] for line in toggles if line[2] == "disable"):
            step(f"specify extension disable {name}, before the removal", run(["specify", "extension", "disable", name], project))
    if step(f"specify bundle remove agentic-{profile}", run(["specify", "bundle", "remove", f"agentic-{profile}"], project)):
        left = [f"left after the removal: {installed}" for installed, _, _ in pairs if (project / installed).exists()]
        say(not left, "no part is left", left)
        if held:
            still = named_in_settings(project, events)
            say(not still, "no event of the kit's is left in the agent's settings", [f"still in the agent's settings: {command}" for command in still])
    return wrong, twice


def main() -> int:
    for stream in (sys.stdout, sys.stderr):   # Spec Kit's words can hold characters that a Windows console cannot print
        stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kit", type=Path, default=Path(__file__).resolve().parents[1], help="a checkout of the kit at the release's tag (default: this one)")
    parser.add_argument("--repository", default=GITHUB, help="the address releases are published at (default: the kit's repository on GitHub)")
    parser.add_argument("--profile", action="append", choices=PROFILES, help="a profile to try (default: all three)")
    parser.add_argument("--keep", type=Path, help="work in this folder, which is empty or not there yet, and leave the projects in it")
    given = parser.parse_args()
    kit, repository, profiles = given.kit.resolve(), given.repository.rstrip("/"), tuple(given.profile or PROFILES)
    if not shutil.which("specify"):
        print("Spec Kit's `specify` is not on the PATH, so nothing was tried.", file=sys.stderr)
        return 2
    version = kit_version(kit)
    about = (run(["specify", "--version"], kit).stdout or "").strip() or "specify"
    print(f"The kit at {kit}: {version}. {about} on {sys.platform}, with Python {sys.version.split()[0]}. Releases at {repository}.", flush=True)
    try:
        there = newest_there(repository)
    except Exception as error:   # no network, no release, or an answer that is no catalog: nothing can be tried
        print(f"The bundle catalog of the newest release at {repository} could not be read: {error}", file=sys.stderr)
        return 2
    if sorted(there) != sorted(f"agentic-{profile}" for profile in PROFILES) or set(there.values()) != {version}:
        print(f"The newest release there lists {there}, and this kit is {version}: they are not the same release. Give --kit a checkout of that release's tag.",
              file=sys.stderr)
        return 2

    work = given.keep or Path(tempfile.mkdtemp(prefix="agentic-release-"))
    wrong, twice = [], []
    try:
        for profile in profiles:
            print(f"{profile}:", flush=True)
            found, again = try_profile(profile, kit, repository, work)
            wrong, twice = wrong + found, twice + again
    finally:
        if not given.keep:
            shutil.rmtree(work, ignore_errors=True)
    if twice:
        print(f"\n{REFUSED}, and the line ran once more:" + "".join(f"\n  {line}" for line in twice))
    if wrong:
        print(f"\n{len(wrong)} not as it should be:" + "".join(f"\n  {line}" for line in wrong))
        return 1
    print(f"\nRelease {version} installs by name from {repository}, file for file what the kit has, and is removed again: {', '.join(profiles)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
