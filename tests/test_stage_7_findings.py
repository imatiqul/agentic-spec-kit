"""What Stage 7 of the live test showed (SVF-1 to SVF-5, docs/design/stage-7-findings.md).

Each test is named after the acceptance criterion it proves. No test reaches GitHub: the reviews come from the file
adapter, which proves nothing about who approved. The projects are the demo's, the multi-app fixture and the kit's
reference example.
Run: python -m pytest tests/test_stage_7_findings.py -q
"""
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions" / "agentic" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agentic_kit import core, demo  # noqa: E402

core.load_plugins(ROOT / "extensions" / "agentic" / "scripts")

import test_both_ways_to_record as bwr  # noqa: E402  (G1 recorded from a review, in the demo's project)
import test_change as tch  # noqa: E402  (the multi-app fixture)
import test_changeset as tcs  # noqa: E402  (the page of a change)
import test_decision_log as tdl  # noqa: E402  (the demo's Lite project with a plan)
import test_decision_review as tdr  # noqa: E402  (reviews in the stand-in)
import test_programme_view as tpv  # noqa: E402  (a parent and its children)
import test_reference as tref  # noqa: E402  (the kit's reference example)

SPEC, CHANGE = tdl.SPEC, tdl.CHANGE
OWN = "is the agent's or CI's own identity"
UNLISTED = "is not listed in roles.yml"
COMMA = "a comma ends a value that is not quoted"
CHILDREN = "## Children of this programme"


def bind(root):
    return tdl.kit(root, "decision", "bind", "--spec", SPEC, "--id", "D-001", "--change", CHANGE)


# ── SVF-1: bind leaves who the account is to the check ───────────────────────────

def test_AC_001_bind_names_the_owners_approval_and_leaves_who_the_account_is_to_the_check(tmp_path):
    root = tdl.lite(tmp_path / "own")
    tdl.write_log(root, tdl.decided())
    line = tdr.line_of(root)
    tdr.stand_in(root, [tdr.review(9, line)], agent_identity=demo.PERSON)  # the owner's own credential runs the command
    code, text = bind(root)
    assert code == 0 and f"D-001 is bound to {CHANGE}#review-9" in text, text
    assert f"{demo.PERSON} {OWN}" in text and "CK-DECISION-REVIEW" in text, "it says what its own run sees, and who judges it"
    assert tdr.entry(root)["review"] == f"{CHANGE}#review-9"
    said = tdl.msgs(tdr.run(root))
    assert any(OWN in m for m in said), said
    tdr.edit_stand_in(root, lambda data: data.update(agent_identity=demo.AGENT))  # as in the pipeline, with its own credential
    result = tdr.run(root)
    assert result.ok, tdl.msgs(result)

    unlisted = tdl.lite(tmp_path / "unlisted")
    tdl.write_log(unlisted, tdl.decided())
    line = tdr.line_of(unlisted)
    tdr.stand_in(unlisted, [tdr.review(9, line)])
    roles = unlisted / core.KIT_DIR / "roles.yml"
    held = yaml.safe_load(roles.read_text(encoding="utf-8"))
    held["people"] = [p for p in held["people"] if p["id"] != demo.PERSON]
    roles.write_text(yaml.safe_dump(held, sort_keys=False), encoding="utf-8")
    code, text = bind(unlisted)
    assert code == 0 and f"{demo.PERSON} {UNLISTED}" in text, text
    assert any(UNLISTED in m for m in tdl.msgs(tdr.run(unlisted)))

    refused = tdl.lite(tmp_path / "refused")
    tdl.write_log(refused, tdl.decided())
    line = tdr.line_of(refused)
    other_outcome = tdr.decision_log.decision_line(SPEC, {**tdr.entry(refused), "outcome": "No."})
    for reviews in ([tdr.review(9, line, reviewer="sam")], [tdr.review(9, line, state="COMMENTED")],
                    [tdr.review(9, "gate G1 approve sha256:" + "0" * 64)], [tdr.review(9, other_outcome)],
                    [tdr.review(9, line, account="Bot")]):
        tdr.stand_in(refused, reviews, agent_identity=demo.PERSON)
        before = (refused / tdl.LOG).read_bytes()
        code, text = bind(refused)
        assert code == 2 and "Nothing was written." in text, (reviews, text)
        assert (refused / tdl.LOG).read_bytes() == before and not (refused / tdl.AUDIT).exists()


# ── SVF-2: a stage that YAML split at a comma ─────────────────────────────────────

def shop(tmp_path):
    root = tmp_path / "shop"
    shutil.copytree(tch.FIXTURE, root)
    tch.git(root, "init", "-q")
    tch.git(root, "add", "-A")
    tch.git(root, "commit", "-q", "-m", "base")
    return root


def rollout(stages: str, deploy: str = "") -> str:
    return f"schema: agentic-rollout/1\n{deploy}stages:\n{stages}"


SPLIT = "  - {name: canary, scope: one tenant, then two, min_duration: 1h}\n  - {name: everyone, scope: all tenants, checks: [smoke]}\n"
QUOTED = "  - {name: canary, scope: \"one tenant, then two\", min_duration: 1h}\n  - {name: everyone, scope: all tenants, checks: [smoke]}\n"
ORDER = ("deploy: [{node: shop-db, phase: expand}, shop-orders, shop-billing, {node: shop-db, phase: contract}]\n"
         "rollback: [shop-billing, shop-orders, shop-db]\nflags: [order-notes]\ncompatibility_window: One release\n")


def test_AC_002_rollout_names_a_stage_key_that_has_no_value(tmp_path):
    root = shop(tmp_path)
    folder = tch.add_spec(root, "shop-orders")  # one deployable node: no order is asked for
    (folder / "rollout.yml").write_text(rollout(SPLIT))
    said = tch.msgs(tch.run(root, "CK-ROLLOUT"))
    assert len(said) == 1, said
    assert "stage 1" in said[0] and "canary" in said[0] and "`then two`" in said[0] and COMMA in said[0], said
    (folder / "rollout.yml").write_text(rollout(QUOTED))
    assert tch.run(root, "CK-ROLLOUT").ok, "quoted, the scope is whole; a key with a value, checks, is not asked about"

    tch.add_spec(root, "shop-db, shop-orders, shop-billing")  # two and more: the order is asked for too
    (folder / "rollout.yml").write_text(rollout(SPLIT, ORDER))
    said = tch.msgs(tch.run(root, "CK-ROLLOUT"))
    assert len(said) == 1 and "`then two`" in said[0], said
    (folder / "rollout.yml").write_text(rollout(QUOTED, ORDER))
    assert tch.run(root, "CK-ROLLOUT").ok

    reference = tref.run("CK-ROLLOUT")
    assert reference.ok and not any("stage" in f.message for f in reference.findings), [f.message for f in reference.findings]


# ── SVF-3: the brief of a parent names its children ───────────────────────────────

def programme(tmp_path):
    """The demo's project with a parent that has a child here and one in another repository, left out of the rollout."""
    root = tmp_path / "programme"
    root.mkdir()
    demo.build_project(root)
    prog = tpv.children({"spec": tpv.FIRST}, {"spec": tpv.FAR, "repo": tpv.REPO, "ref": tpv.PIN}, rollout=[tpv.FIRST])
    demo._write(root, f"specs/{tpv.PARENT}/spec.md", tpv.spec_md(tpv.PARENT, "Totals everywhere", programme=prog))
    demo._write(root, f"specs/{tpv.FIRST}/spec.md", tpv.spec_md(tpv.FIRST, "A total on every order", parent=tpv.PARENT))
    demo._git(root, "init", "-q")
    demo._git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    demo._commit(root, "a programme")
    return root


def brief(root, spec):
    code, text = tpv.kit(root, "brief", "--spec", spec, "--gate", "G1", "--write")
    assert code == 0, text
    return (root / "specs" / spec / "briefs" / "G1.md").read_text(encoding="utf-8")


def children_section(text):
    assert CHILDREN in text, text
    return text.split(CHILDREN + "\n", 1)[1].split("\n## ", 1)[0]


def test_AC_003_the_brief_of_a_parent_names_its_children_from_its_own_front_matter(tmp_path):
    root = programme(tmp_path)
    found = children_section(brief(root, tpv.PARENT))
    assert "orders-api" in found, "the shared contract"
    assert f"changeset --spec {tpv.PARENT}" in found and "evidence" in found, "where the children stand is on the page"
    assert f"`{tpv.FIRST}`, in this repository" in found
    assert f"`{tpv.FAR}` in `{tpv.REPO}`, pinned to `{tpv.PIN[:7]}`" in found
    far = next(row for row in found.splitlines() if tpv.FAR in row)
    assert "rollout order" in far, far

    demo._write(root, f"{core.KIT_DIR}/decisions/{tpv.FIRST}/G1.yml",
                yaml.safe_dump({"spec": tpv.FIRST, "gate": "G1", "decision": "approve"}))
    assert children_section(brief(root, tpv.PARENT)) == found, "nothing outside the parent's front matter is read"

    assert CHILDREN not in brief(root, tpv.FIRST), "a spec that has no programme has no such section"


# ── SVF-4: the page says when a review a record names was dismissed ───────────────

def gate_line(root):
    return next(row for row in tcs.page(root).splitlines() if row.startswith(f"- **{bwr.GATE}:**"))


def test_AC_004_the_page_says_when_the_review_a_record_names_was_dismissed(tmp_path):
    root = tmp_path / "stands"
    _, line, recorded = bwr.project(root)
    before = gate_line(root)
    assert f"{CHANGE}#review-2" in before and "dismissed" not in before, before
    bwr.reviews(root, lambda found: (bwr.dismiss(found), found.append(demo._review(3, demo.PERSON, recorded, line))))
    after = gate_line(root)
    assert "review 2" in after and "dismissed" in after and "review 3" in after and "same line for the same evidence" in after, after
    assert after.startswith(before), "the line is as before, and says more"

    alone = tmp_path / "alone"
    bwr.project(alone)
    bwr.reviews(alone, bwr.dismiss)
    said = gate_line(alone)
    assert "review 2" in said and "dismissed" in said and "no later review" in said, said

    demo._remove(alone / ".git")  # no git repository of its own: the channel is not asked. Not shutil.rmtree: git's objects are read-only on Windows
    assert "dismissed" not in gate_line(alone)


# ── SVF-5 and SVF-1: the documents ────────────────────────────────────────────────

def test_AC_005_the_documents_say_what_stage_7_showed_and_ran():
    review = (ROOT / "docs" / "design" / "decision-review.md").read_text(encoding="utf-8")
    assert "leaves who the account is to `CK-DECISION-REVIEW`" in review
    limits = (ROOT / "docs" / "limits.md").read_text(encoding="utf-8")
    assert "relayed from a browser" in limits
    assert "has still not run end to end" in limits
    assert "builds no page" in limits
    assert "the same two pairs as on 2026-11-27" in limits
