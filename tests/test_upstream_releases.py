"""Which Spec Kit releases the kit accepts (UPR-1 to UPR-6, docs/design/upstream-releases.md).

Each test is named after the acceptance criterion it proves. AC-004 is the newcomer's walk, tests/test_install_walk.py,
as it stands: it needs Spec Kit, and it passes on whichever release of the range is installed where the tests run.
No test reaches the network.
Run: python -m pytest tests/test_upstream_releases.py -q
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions" / "agentic" / "scripts"))

from agentic_kit import selftest  # noqa: E402
from agentic_kit.__main__ import main  # noqa: E402
from agentic_kit.core import KIT_DIR, Context, Source, run_check  # noqa: E402

KIT = f"{KIT_DIR}/kit.yml"
MARKER = ".specify/init-options.json"


def ends():
    """The oldest release the kit supports and the newest it was tested with, as the kit's code holds them (UPR-3)."""
    from agentic_kit import upstream
    return upstream.OLDEST, upstream.NEWEST_TESTED


def after(release: str, minor: bool = False) -> str:
    major, mid, patch = (int(n) for n in release.split("."))
    return f"{major}.{mid + 1}.0" if minor else f"{major}.{mid}.{patch + 1}"


def before(release: str) -> str:
    major, mid, patch = (int(n) for n in release.split("."))
    return f"{major}.{mid}.{patch - 1}" if patch else f"{major}.{mid - 1}.0"


def set_up(root: Path, marker) -> Path:
    """A folder as `specify init` leaves it, as far as the kit reads it: the file that names the release."""
    (root / ".specify").mkdir(parents=True)
    if marker is not None:
        (root / MARKER).write_text(marker if isinstance(marker, str) else json.dumps(marker), encoding="utf-8")
    return root


def init(root: Path, *more: str) -> int:
    return main(["--root", str(root), "init", "--profile", "lite", "--repository", "o/r", *more])


def pinned(root: Path) -> str:
    return yaml.safe_load((root / KIT).read_text(encoding="utf-8"))["upstream"]["speckit"]


def check(root: Path):
    src = Source(root)
    return run_check("CK-UPSTREAM-PIN", Context(src, src))


def said(result) -> list[str]:
    return [f.message for f in result.findings]


# ── UPR-1: init writes the release the project was set up with ────────────────────

def test_AC_001_init_pins_the_release_the_project_was_set_up_with(tmp_path, capsys):
    newest = set_up(tmp_path / "newest", {"speckit_version": "1.4.8", "integration": "claude"})
    assert init(newest) == 0
    assert pinned(newest) == "1.4.8", "the release `specify init` recorded is the project's pin"
    result = check(newest)
    assert result.ok and not result.notes, (said(result), result.notes)

    with_v = set_up(tmp_path / "with-v", {"speckit_version": "v1.4.5"})
    assert init(with_v) == 0 and pinned(with_v) == "1.4.5"

    oldest, _ = ends()
    for name, marker in (("none", None), ("empty", {}), ("words", {"speckit_version": "the newest"}), ("broken", "{not json")):
        bare = set_up(tmp_path / name, marker)
        assert init(bare) == 0
        assert pinned(bare) == oldest, (name, "with no release on record, the pin is the oldest the kit supports")

    kept = set_up(tmp_path / "kept", {"speckit_version": "1.4.3"})
    assert init(kept) == 0 and pinned(kept) == "1.4.3"
    (kept / MARKER).write_text(json.dumps({"speckit_version": "1.4.8"}), encoding="utf-8")
    assert init(kept) == 0 and pinned(kept) == "1.4.3", "a kit.yml that exists is left as it is"
    assert init(kept, "--force") == 0 and pinned(kept) == "1.4.8"
    capsys.readouterr()


# ── UPR-2: the check holds a project to its pin, and says where the pin stands ────

def both(root: Path, pin: str, installed: str | None = None) -> None:
    kit = yaml.safe_load((root / KIT).read_text(encoding="utf-8"))
    kit["upstream"] = {"speckit": pin}
    (root / KIT).write_text(yaml.safe_dump(kit, sort_keys=False), encoding="utf-8")
    (root / MARKER).write_text(json.dumps({"speckit_version": pin if installed is None else installed}), encoding="utf-8")


def test_AC_002_the_check_says_where_the_pin_stands(tmp_path):
    selftest.build_sample(tmp_path)
    oldest, newest = ends()

    for at in (oldest, newest):
        both(tmp_path, at)
        result = check(tmp_path)
        assert result.ok and not result.notes, (at, said(result), result.notes)

    for later in (after(newest), after(newest, minor=True), after(newest) + ".dev0", "v" + after(newest)):
        both(tmp_path, later)
        result = check(tmp_path)
        assert result.ok, (later, said(result))
        assert len(result.notes) == 1 and later.lstrip("v") in result.notes[0] and newest in result.notes[0], (later, result.notes)
        assert "pipeline" in result.notes[0], "the note says what tested means"

    both(tmp_path, before(oldest))
    result = check(tmp_path)
    assert not result.ok and any(oldest in m and "or later" in m for m in said(result)), said(result)

    for pin, installed in ((oldest, newest), (newest, oldest), (after(newest), newest)):
        both(tmp_path, pin, installed)
        result = check(tmp_path)
        assert any(f"Spec Kit {installed} is installed but kit.yml pins {pin}" in m for m in said(result)), (pin, installed, said(result))

    both(tmp_path, "the newest")
    result = check(tmp_path)
    assert result.ok and any("compared with nothing" in n for n in result.notes), (said(result), result.notes)


# ── UPR-3, UPR-4: one place for the two ends, and everything in step with it ─────

def test_AC_003_the_manifests_the_pipeline_and_the_guide_agree_with_the_two_ends():
    oldest, newest = ends()
    manifests = [p for pattern in ("extensions/*/extension.yml", "presets/*/preset.yml", "bundles/*/bundle.yml", "workflows/*/workflow.yml")
                 for p in sorted(ROOT.glob(pattern))]
    assert len(manifests) >= 17, [p.as_posix() for p in manifests]
    for path in manifests:
        asked = (yaml.safe_load(path.read_text(encoding="utf-8")).get("requires") or {}).get("speckit_version")
        assert asked == f">={oldest}", (path.relative_to(ROOT).as_posix(), asked)

    template = (ROOT / "extensions" / "agentic" / "templates" / "kit.yml").read_text(encoding="utf-8")
    assert 'speckit: "__SPECKIT__"' in template, "init fills the pin; the template names no release"

    pipeline = yaml.safe_load((ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8"))
    windows = " ".join(str(step.get("run", "")) for step in pipeline["jobs"]["windows"]["steps"])
    assert f'"specify-cli=={oldest}"' in windows, "the Windows job installs the oldest release"
    rows = {row["python"]: row for row in pipeline["jobs"]["tests"]["strategy"]["matrix"]["include"]}
    assert rows["3.13"].get("speckit") == newest, "the Linux job on Python 3.13 installs the newest tested release"
    assert not rows["3.10"].get("speckit"), "the Linux job on Python 3.10 runs without Spec Kit"
    linux = " ".join(f"{step.get('run', '')} {step.get('env', '')}" for step in pipeline["jobs"]["tests"]["steps"])
    assert "matrix.speckit" in linux and "specify-cli==" in linux, "and its install step takes the release from the matrix"

    guide = (ROOT / "docs" / "install.md").read_text(encoding="utf-8")
    assert oldest in guide and newest in guide


# ── UPR-4: on Linux the walk is the bash script's, whatever else the runner has ────

def test_AC_004_off_windows_the_walk_runs_the_bash_script_alone_even_where_powershell_is_installed(monkeypatch):
    """GitHub's Linux and macOS runners have PowerShell. install.ps1 writes its paths with backslashes, for Windows."""
    sys.path.insert(0, str(ROOT / "tests"))
    import test_install_walk as walk

    def which(name, *args, **kwargs):
        return f"/usr/bin/{name}" if name in ("pwsh", "powershell", "bash", "git", "specify") else None

    monkeypatch.setattr(walk.shutil, "which", which)
    monkeypatch.setattr(walk.os, "name", "posix")
    assert [name for name, _, _ in walk.installers()] == ["install.sh"]
    monkeypatch.setattr(walk.os, "name", "nt")
    monkeypatch.setattr(walk, "bash_program", lambda: "C:/Program Files/Git/bin/bash.exe")
    assert [name for name, _, _ in walk.installers()] == ["install.ps1", "install.ps1-windows-powershell", "install.sh"], \
        "on Windows both scripts, its own first, and that one under each PowerShell (WIN-13)"


# ── UPR-5: the documents ───────────────────────────────────────────────────────────

def test_AC_005_the_guide_installs_spec_kit_without_naming_one_release():
    guide = (ROOT / "docs" / "install.md").read_text(encoding="utf-8")
    first = next(line for line in guide.splitlines() if line.startswith("uv tool install"))
    assert first.split("#")[0].split() == ["uv", "tool", "install", "specify-cli"], first
    limits = (ROOT / "docs" / "limits.md").read_text(encoding="utf-8")
    assert "passes with a note" in limits
    assert "before upstream publishes it" in limits


# ── UPR-6: the newest tested release moved to 1.5.0, and what names it followed ───

def test_AC_006_the_newest_tested_release_is_1_5_0_and_what_names_it_agrees(tmp_path):
    oldest, newest = ends()
    assert (oldest, newest) == ("1.4.3", "1.5.0")

    release = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8"))
    tested = " ".join(str(step.get("run", "")) for step in release["jobs"]["tested"]["steps"])
    assert f'"specify-cli=={newest}"' in tested, "the release workflow's job that tests installs the newest tested release"
    whole = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert whole.count("specify-cli") == 1, "and no other release, in no other job"

    def text(rel: str) -> str:
        return " ".join((ROOT / rel).read_text(encoding="utf-8").split())

    says = {"NOTICE.md": [f"tested through `specify-cli` {newest} (2026-12-09)"],
            "README.md": [f"its pipeline installs it through {oldest} and {newest}"],
            "docs/install.md": [f"the kit is tested with {oldest} and {newest}", f"{oldest}, on Windows, and {newest}, the newest on PyPI on 2026-12-12, on Linux",
                                f"On a release newer than {newest}, `doctor` passes"],
            "docs/limits.md": [f"The newest tested release is Spec Kit {newest}, since 2026-12-12", "when this was written, that job had not run on GitHub with 1.5.0",
                               "Nothing was tried with 1.5.0 on Windows or macOS"],
            "docs/prompts/00-charter.md": [f"tested through `specify-cli` {newest}, dated 2026-12-09", "Amended 2026-12-12: tested through 1.5.0", '"move to 1.5.0"']}
    for rel, each in says.items():
        for words in each:
            assert words in text(rel), f"{rel} does not say: {words}"
        for gone in ("tested through `specify-cli` 1.4.8", "tested with 1.4.3 and 1.4.8", "through 1.4.3 and 1.4.8", "newer than 1.4.8", "is still 1.4.8"):
            assert gone not in text(rel), f"{rel} still names 1.4.8 as the newest tested release: {gone}"

    selftest.build_sample(tmp_path)
    for at, noted in (("1.4.8", False), ("1.4.9", False), ("1.5.0", False), ("1.5.1", True), ("1.6.0", True)):
        both(tmp_path, at)
        result = check(tmp_path)
        assert result.ok and bool(result.notes) is noted, (at, said(result), result.notes)
        assert not noted or "1.5.0" in result.notes[0], (at, result.notes)
