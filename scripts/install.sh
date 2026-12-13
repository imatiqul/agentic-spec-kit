#!/usr/bin/env bash
# Install agentic-spec-kit into an initialised Spec Kit project.
# Usage: scripts/install.sh <project-dir> <lite|standard|regulated> [pack]
# Run it again, with the same profile, to take a newer kit: docs/upgrade.md.
# It installs what the bundle of the profile lists (bundles/, held to this script by tests/test_releases.py). From a
# published release of the kit the bundle installs by its name instead, with no clone: docs/install.md, "Install by name".
# docs/remove.md says how the parts are taken out again.
set -euo pipefail
kit="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
project="${1:?project directory}"; profile="${2:?lite, standard or regulated}"; pack="${3:-}"
case "$profile" in lite|standard|regulated) ;; *) echo "unknown profile: $profile" >&2; exit 2;; esac
cd "$project"
[ -d .specify ] || { echo "run 'specify init' in $project first" >&2; exit 2; }
specify extension add --dev "$kit/extensions/agentic" --force
[ -n "$pack" ] && specify extension add --dev "$kit/extensions/agentic-$pack" --force
if [ "$profile" != lite ]; then
  specify extension add --dev "$kit/extensions/agentic-system" --force
  specify extension add --dev "$kit/extensions/agentic-quality" --force
  specify extension add --dev "$kit/extensions/agentic-product" --force
  specify extension add --dev "$kit/extensions/agentic-connect" --force
fi
specify extension add --dev "$kit/extensions/agentic-team" --force
if [ -d ".specify/presets/agentic-$profile" ]; then  # installed before: Spec Kit refuses to add a preset twice, and updates it in place (REL-1)
  specify preset update "agentic-$profile" --dev "$kit/presets/agentic-$profile"
else
  specify preset add --dev "$kit/presets/agentic-$profile"
fi
specify workflow step add agentic-gate --dev "$kit/steps/agentic-gate" --force
for wf in agentic-sdd agentic-sdd-team agentic-sdd-sequential; do specify workflow add --dev "$kit/workflows/$wf"; done
# Python compiles the kit's code where it runs. Those files are per machine and do not belong in the repository (LIV-9).
[ -e .specify/extensions/.gitignore ] || printf '%s\n' "# Python compiles the kit's code where it runs. The compiled files are per machine and are not kept." '__pycache__/' > .specify/extensions/.gitignore
echo
echo "Installed. Next:"
echo "  python .specify/extensions/agentic/scripts/agentic.py init --profile $profile --repository <owner/name>${pack:+ --pack $pack}"
echo "  python .specify/extensions/agentic/scripts/agentic.py team init --runtimes <claude,copilot,sequential>"
echo "  python .specify/extensions/agentic/scripts/agentic.py doctor"
if [ ! -f .specify/init-options.json ]; then  # LIV-10
  echo
  echo "Note: Spec Kit was never set up in this project (there is no .specify/init-options.json)."
  echo "  The kit's code is installed and its checks run. No coding agent has the kit's commands,"
  echo "  and CK-UPSTREAM-PIN cannot run, until 'specify init' has run here."
fi
