# Attribution

agentic-spec-kit builds on [github/spec-kit](https://github.com/github/spec-kit)
(MIT, Copyright GitHub, Inc.): built on `v1.4.3` (commit `980b3d0`, 2026-11-19) and
tested through `specify-cli` 1.4.8 (2026-12-04).
It is delivered as extensions, presets, workflows and bundles on unmodified upstream.
It is not affiliated with or endorsed by GitHub.

Design references studied during the Phase 0 audit (no code copied):

| Project | Licence | What it informed |
|---|---|---|
| praveenlavu/spec-kit-ado | MIT | Approver identities separate from the agent; sign-off bound to a content hash |
| schwichtgit/spec-gates | MIT | One policy enforced at agent, git and CI boundaries |
| rdryfoos/specassay | MIT | Durable IDs and a deterministic trace gate |

Any code later adapted from these or other projects will be listed here with its
source, licence and commit.
