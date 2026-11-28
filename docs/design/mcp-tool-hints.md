# The MCP server's tool hints, as the specification defines them

- **Phase and date:** Phase 12, after the live test on HealthQCopilot; 2026-11-28 (UTC)
- **Upstream and reference:** github/spec-kit `v1.4.3`; `docs/design/mcp-server.md` (MCP-1 to MCP-21); `docs/design/mcp-first-write.md` (MCW-1 to MCW-8); the MCP specification, revision 2026-07-28
- **Requirement IDs covered:** HNT-1 to HNT-5, new with this document. They change what `tools/list` says about each tool, and one refusal of `decision_add`. No check and no rule changes
- **Assumptions:**
  1. On 2026-11-28 the owner asked for the best values of the hints, from the specification's own pages. `mcp-first-write.md` took them from the official `mcp` package for Python. The specification's schema for 2026-07-28 agrees with that package on every default (source 1).
  2. A hint is a hint. The specification says a client should not make decisions on hints from a server it does not trust (sources 1 and 2). What a hint is for is a client that does trust the server: it may skip a confirmation for a tool that only reads, and warn for one that may destroy. So a hint has to be true of the tool, and as narrow as the tool is.
  3. "Open world" is a matter of where the tool reaches. The specification's example: a web search's world is open, a memory tool's is closed (source 1). Of this server's tools, two ask the project's enforcement adapter, which for GitHub asks GitHub through `gh`: `checks_run` (the approval checks) and `changeset_get` (the pull requests of a change). Every other tool reads the project's own files and its git, and `decision_add` writes two of them.
- **Unverified:** no MCP client such as Claude Code, GitHub Copilot or Cursor has shown what it does with these hints

## Why

The server already sent hints: `readOnlyHint` and `openWorldHint` on every tool, and on `decision_add` also `destructiveHint` and `idempotentHint`. Read against the specification, three of them were not as good as they could be:

- `checks_run` said its world was open, and `changeset_get` said it was closed. Both reach exactly as far as the project's adapter: GitHub where the adapter is GitHub, nothing beyond the project's files where it is the file adapter.
- `decision_add` said it only adds, `destructiveHint: false`. It writes the log anew in the kit's form, so a comment that a person put in the log is lost (`extensions/agentic-mcp/README.md` said so). The header of every log says that a person may edit it.
- Since 2025-06-18 a tool has a `title` of its own, beside `name`, and the specification shows it first (sources 1 and 3). The server gave the title only inside the annotations.

## Requirements

| ID | Requirement |
|---|---|
| HNT-1 | Every tool has a title for people. Under 2025-06-18, 2025-11-25 and 2026-07-28, its entry in `tools/list` carries it as `title`, beside `name`, and the same text as `annotations.title`. Under 2025-03-26 it carries it as `annotations.title` only, since `title` beside `name` came with 2025-06-18. Under 2024-11-05 it carries neither. |
| HNT-2 | A tool that only reads carries `readOnlyHint: true`, and neither `destructiveHint` nor `idempotentHint`: the specification calls both meaningful only where `readOnlyHint` is false. |
| HNT-3 | `openWorldHint` is false for `specs_list`, `gate_status`, `spec_read`, `decisions_list`, `search`, `context_pack`, `why` and `decision_add`. For `checks_run` and `changeset_get` it is true where `kit.yml` names an enforcement adapter other than `file`, and where `kit.yml` cannot be read when the server starts; it is false where `kit.yml` names `file`. The server settles this once, when it starts, so the list does not change while it runs. A call that would then reach further than the server said is refused (`pull-request-9-review.md`, PNR-2), and a server that said closed holds the kit in its process to the file adapter for as long as it runs (PNR-4). |
| HNT-4 | `decision_add` carries `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: true` and `openWorldHint: false` (MCW-6). So that `destructiveHint: false` stays true, the tool only adds: where the log is there and its text is not the text the kit writes for the entries it holds, because a person added a comment, laid it out in their own way or left a field empty, the tool refuses and writes nothing, since writing the log anew would lose that. The refusal names the file and says how a person adds the question instead. Line ends aside: a log in the kit's form with Windows line ends is added to. The comparison is of bytes, so a log with bytes that are not UTF-8 is refused too (`pull-request-9-review.md`, PNR-1). A second call with the same arguments writes nothing (MCW-3), which is what `idempotentHint: true` says. |
| HNT-5 | The README gives each tool's hints, says that they are hints, and says that a client should not trust hints from a server it does not trust. `docs/design/mcp-server.md` and `docs/design/mcp-first-write.md` point to this document, and `docs/limits.md` says what HNT-4 refuses. |

## Acceptance criteria

- **AC-001** (verifies HNT-1): Given the server under each of the five revisions, When `tools/list` is asked, Then under 2026-07-28, 2025-11-25 and 2025-06-18 each tool has a `title` that is not empty and is the same as its `annotations.title`; under 2025-03-26 each has `annotations.title` and no `title`; under 2024-11-05 neither.
- **AC-002** (verifies HNT-2, HNT-3): Given a project whose `kit.yml` names the GitHub adapter, Then every tool but `decision_add` has the annotations `title`, `readOnlyHint: true` and `openWorldHint`, and no others; `openWorldHint` is true for `checks_run` and `changeset_get` and false for the rest. Given the file adapter, Then it is false for all. Given a `kit.yml` that cannot be read, Then it is true for the two.
- **AC-003** (verifies HNT-4): Then `decision_add` has the four hints of HNT-4. Given a log that the kit wrote, When `decision_add` adds a question, Then it is added. Given the same log with Windows line ends, Then the same. Given the log with a comment line added, or with a field left empty, Then the call is refused, the result says why and how a person adds the question, and the log and the audit log are as they were, byte for byte. Given a call that added a question, When it is made again with the same arguments, Then neither file changes.
- **AC-004** (verifies HNT-5): Then the README names each tool with its hints, the words "hints" and "trust", and this document; `mcp-server.md` and `mcp-first-write.md` name this document; `docs/limits.md` says that `decision_add` refuses a log that holds what the kit would not write again.

## What this does not do

- Make a client honour a hint. A hint describes the tool; what a client does with it is the client's own.
- Keep a comment in a log that `agentic.py decision` writes. A person who runs that command writes the log in the kit's form, as before.
- Add a hint the specification does not have. Its interest group discusses more (source 4); none is in 2026-07-28.

## Sources

1. The MCP specification, revision 2026-07-28, schema: `ToolAnnotations` and `Tool` (https://modelcontextprotocol.io/specification/2026-07-28/schema), read on 2026-11-28. Each hint with its default: `readOnlyHint` false, `destructiveHint` true, `idempotentHint` false, `openWorldHint` true; `destructiveHint` and `idempotentHint` "meaningful only when `readOnlyHint == false`"; the display order `title`, `annotations.title`, `name`; the open world of a web search and the closed one of a memory tool; and that a client should not decide on hints from an untrusted server.
2. The MCP specification, revision 2026-07-28, "Tools" (https://modelcontextprotocol.io/specification/2026-07-28/server/tools), read on 2026-11-28: a client must treat tool annotations as untrusted unless they come from a trusted server.
3. The MCP specification, revision 2025-06-18, changelog, found on 2026-11-28 through a web search that quoted it: a `title` field for display names, so that `name` can be a programmatic identifier (pull request 663 of the specification). The page itself was not opened: opening it needed an approval that nobody gave at the time.
4. "Tool annotations" on the MCP blog, 2026-03-16 (https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/), read on 2026-11-28: its advice to server authors, which these values follow (`readOnlyHint: true` on tools that read, `destructiveHint: false` on tools that add, `openWorldHint: false` on tools whose domain is closed), and the proposals for new hints that its interest group discusses.
