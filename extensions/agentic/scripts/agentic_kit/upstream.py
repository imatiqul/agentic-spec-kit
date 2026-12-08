"""The Spec Kit releases this version of the kit accepts (UPR-1 to UPR-3, docs/design/upstream-releases.md).

The two ends are written here and nowhere else in the code. tests/test_upstream_releases.py keeps the manifests, the
kit's own pipeline and the install guide in step with them.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

OLDEST = "1.4.3"         # charter D6: the release the kit was built on. Every manifest of the kit asks for it or later.
NEWEST_TESTED = "1.4.8"  # the newest release the kit's own pipeline installs the kit through (.github/workflows/tests.yml)
MARKER = ".specify/init-options.json"  # `specify init` records the release that set the project up here

_RELEASE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")


def numbers(release) -> tuple[int, int, int] | None:
    """A release by its three numbers. What follows them, as in 1.4.9.dev0, is left out. None where it reads as no release."""
    found = _RELEASE.match(str(release or "").strip())
    return (int(found.group(1)), int(found.group(2)), int(found.group(3))) if found else None


def plain(release) -> str:
    """A release as kit.yml holds it: without a leading v."""
    return str(release or "").strip().lstrip("v")


def set_up_with(root: Path) -> str:
    """The release `specify init` recorded for the project at `root`. Where it recorded none that reads as a release,
    the oldest the kit supports (UPR-1)."""
    try:
        recorded = json.loads((Path(root) / MARKER).read_text(encoding="utf-8")).get("speckit_version")
    except (OSError, ValueError, AttributeError):
        return OLDEST
    return plain(recorded) if isinstance(recorded, str) and numbers(recorded) else OLDEST
