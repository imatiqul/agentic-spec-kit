# Try it, and your first day

The kit on its own sample project: first the self-test, then four commands and a demo. Until 2026-12-16 this was part of the [README](../../README.md).

## Try it
```bash
python3 -m venv .venv            # a virtual environment, in a folder this repository ignores
. .venv/bin/activate             # from here on, `python` is the environment's own
pip install pyyaml
python extensions/agentic/scripts/agentic.py selftest     # every check fails on its broken fixture
```
The self-test takes under a minute. Then go on to [Your first day](#your-first-day): four commands on the sample project, each of which takes about a second.

The virtual environment is there for two reasons. Debian and Ubuntu refuse `pip install` into the system's own Python, with `error: externally-managed-environment`. And inside one, `python` exists even where the system has only `python3`. On Windows the same steps are `py -m venv .venv` and `.venv\Scripts\activate`. A person has not run them: [`docs/limits.md`](../limits.md) says what has run on Windows and what has not.

To run the kit's own tests as well, which takes a few minutes: `pip install pytest`, then `python -m pytest tests -q`.

See [`docs/install.md`](../install.md) to install it into a Spec Kit project, or ask your coding agent: the skill `agentic-spec-kit-install` does the same steps.

## Your first day

Do "Try it" first. Then run four commands against the small sample project in `fixtures/multi-app`. It is a deliberately small system: two services, a shared library, a shared database and an external API. It has a `kit.yml`, a `roles.yml` that lists three invented people, a system map and one spec. None of the four commands writes to it.

```mermaid
flowchart LR
    A["Step 1: doctor<br/>Can approvals be<br/>trusted here?"] --> B["Step 2: check<br/>Run every check"]
    B --> Q{"FAIL or NOT RUN<br/>on any line?"}
    Q -- "yes" --> F["Read the line under it.<br/>Fix the cause,<br/>never the check"]
    F --> B
    Q -- "no" --> C["Step 3: report gates<br/>Which gate is open,<br/>and who approves it"]
    C --> D["Step 4: gate<br/>What one gate needs"]
```

```bash
python extensions/agentic/scripts/agentic.py --root fixtures/multi-app doctor
python extensions/agentic/scripts/agentic.py --root fixtures/multi-app check
python extensions/agentic/scripts/agentic.py --root fixtures/multi-app report gates
python extensions/agentic/scripts/agentic.py --root fixtures/multi-app gate --spec 001-money-format --gate G1
```

The sample project is not finished on purpose, so the first two commands report problems. Read them, and leave the sample as it is: the kit's own tests use it. In a project of your own you would fix the cause and run `check` again. This is what `doctor` printed on 2026-11-22:

```text
ok       CK-PROFILE
ok       CK-ROLES
         note: separation of duties: pat holds 2 approving roles (product-owner, solutions-architect)
         note: separation of duties: sam holds 2 approving roles (engineering-manager, qa)
NOT RUN  CK-UPSTREAM-PIN
         .specify/init-options.json is missing, so the installed Spec Kit version is unknown
FAIL     CK-ENFORCE-SETUP
         CK-ENFORCE-SETUP: there is no CODEOWNERS file, so changes to roles, waivers and the constitution need no owner review
         CK-ENFORCE-SETUP: enforcement adapter: the file adapter is for tests only; no approval is bound to an identity
NOT RUN  CK-CRED
         the file adapter holds no description of the agent credential

2 passed, 1 failed, 2 not run

What this means:
  - The file adapter is configured. Approvals are NOT bound to any identity. Use it for tests only.
  - Until the items above are fixed, approver rules (GOV-6, GOV-7, GOV-16) are convention, not enforcement.
  - Identity binding protects only while the agent cannot use an approver's credentials.
```

How to read it:

- Each check prints one line: a result, then the id of the check.
- `ok` means the rule holds.
- `FAIL` means a rule is broken. Each line under it gives the id again, then what is wrong, then the file in square brackets when there is one. Here two things are wrong with the same rule.
- `NOT RUN` means the check could not run. The line under it says why. It is not a pass.
- A line that starts with `note:` is information. It fails nothing.
- The line `2 passed, 1 failed, 2 not run` counts the results. The command also ends with an exit code: 0 when everything passed, 1 when a check failed, 2 when a check could not run. In a Lite project `check` treats "could not run" as a warning.
- `doctor` alone adds the last lines. They say what the result means for trust in approvals.
- `agentic.py list` prints every check with one line that says what it requires.

Steps 3 and 4 show where the work stands. `report gates` prints one row for each spec, with `approved`, `open` or `later` under each gate, and the roles needed at the open gate. `gate` prints the evidence files of one gate, the roles that must approve it, and the line a reviewer pastes.

In a project that has the kit installed the commands are the same. Only the path changes: `python .specify/extensions/agentic/scripts/agentic.py <command>`, with no `--root`.

Then watch a gate close. None of the four commands writes anything, so none of them shows a decision being made. This one does, in a throwaway project of its own:

```bash
python extensions/agentic/scripts/agentic.py demo
```

It takes a few seconds and shows three things, each with the kit's own commands and what they print. An approval by the agent's own account fails `CK-APPROVER`. An approval by a person listed in `roles.yml` passes, and the board shows the gate as approved. One edit to the approved spec opens the gate again. In that project a file plays GitHub. It is a stand-in and proves nothing about who approved; the demo says so when it starts and when it ends. `--keep` leaves the project in place for you to look at.

What you do yourself, day to day:

- Run `check` before you ask for a review, and read every `FAIL` and `NOT RUN`.
- Fix the cause, not the check. A skipped test or a switched-off lint rule needs a waiver.
- Put the id of the acceptance criterion in the name of the test that proves it, as in `test_AC_001_reply_contains_name`. That is how the kit links a test to a criterion.
- When you commit work for a task yourself, end the commit message with a line `Work-Item: <spec>/<task>`, and change only that task's files in the commit. That is how a line of code is traced back to its task.
- If you hold a role at a gate, read the brief and the evidence. Then approve or reject in a pull-request review, with the line that `gate` prints on a line of its own. You may not approve a change you wrote, unless the project allows that exception.
- Never write a decision record for a review that was not given. Never push to the default branch.
