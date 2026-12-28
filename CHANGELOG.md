# Changelog

## [0.9.0] - 2026-12-29

- Added skill lookup, pending local action discovery, review status and rejection to the MCP interface. Existing tool names and the separate upstream reviewer CLI are unchanged.
- Added structured MCP results alongside JSON text for jev_decide and agent_run. Direct FastMCP Python callers now receive both content and structured data for those two tools.
- Added tool annotations, field descriptions, input limits and concrete guidance on side effects, provider use and errors.
- Restored the missing final liability clause of the standard MIT text, retained the original attribution, declared the license using SPDX metadata and added the Glama maintainer manifest. Use MCP Python SDK 1.12 or newer within 1.x.

## [0.8.0] - 2026-12-29

- Added opt-in Gemini Decision 2 text Choice support. Set `PERMITMCP_PROVIDER=gemini` with a separate `GEMINI_API_KEY`. Automatic provider selection is unchanged.
- Published 180 live choices on 60 paired When2Call questions, including unnecessary call counts, latency and per-question data. JEV 1.16 picked the fewest unnecessary calls in this sample.
- Added a repeatable three-provider evaluation runner. Configured third-party tools continue to use local policy and independent approval.

## [0.7.0] - 2026-12-29

- Choose a TypeSafe Jev version with `JEV_MODEL`. Existing installations keep `jev-latest` and automatic offline mode when no JEV key is configured.
- Added an opt-in Celeris 1.1 Decision adapter with separate credentials and provider attribution. Explicit hosted modes require their own key. There is no cross-provider fallback.
- Extended the offline showcase to compare two confidence levels for the same proposed read. Low-confidence allows require approval.
- Kept configured upstream calls on local policy, SQLite review and single-use permits. Hosted adapters were tested with simulated HTTP responses only.

## [0.6.0] - 2026-12-29

- Added a local stdio demo covering a denied backup deletion, draft approval and replay prevention.

- Upstream approvals can be stored in SQLite (`PERMITMCP_DB`), so a pending action survives a server restart and expires after one hour.
- Added the `permit-mcp-approvals` CLI (`list`, `approve`, `reject`, `log`) and the `upstream_resume` MCP tool. A person decides in a separate terminal; the Agent can only resume an approved action, once.
- `upstream_approve` is registered only when `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` is set, so an Agent's client can run without an upstream approval tool.
- Added an audit log that records the argument digest, never the arguments.

## [0.5.0] - 2026-09-29

- Added owner-configured stdio MCP discovery and permit-gated calls for selected external tools, with schema validation and deterministic allow/review/deny rules.
- Added local-only upstream command configuration, separate approval secret for MCP approval, Python package entry points, and an independent `mcp-server-time` integration test.
- Existing sample and controlled-agent paths remain available. The third-party server has its own behavior and permissions; this is not an operating-system sandbox.

## [0.4.0] - 2026-09-27

### Added
- Extracted a reusable `ControlChain` for policy, optional decision provider, approval, one-time `ExecutionPermit`, and executor flow.
- Added an explicit safe argument projection for external control decisions; caller-supplied descriptions are excluded from provider requests, while the complete proposal digest remains bound to each permit.
- Added a separate repository-owned stdio MCP service with a fixed `read_sample` tool, called through a real permit-gated `tools/call`.

### Tests and limits
- 98 passed, 1 skipped locally on Windows; the skipped test requires Windows symbolic-link privileges. Python 3.11, 3.12, and 3.13 CI passed on the accepted implementation commit.
- Covered upstream startup, timeout, protocol and tool errors, approval, denial, replay, expiry, and argument binding.
- Validation covers only the fixed repository-owned stdio MCP service. There is no general MCP proxy or operating-system sandbox. The real JEV API was not revalidated for this release.

## [0.3.0] - 2026-09-25

### Added
- Controlled Agent execution loop with `ActionProposal`, deterministic policy, and a JEV-backed `DecisionController`.
- Application-layer `allow` / `review` / `deny` control, one-time `ExecutionPermit`, sandboxed local tools, and explicit approval for review actions.
- FastMCP tools `controlled_agent_run` and `approve_action`, matching HTTP endpoints, and structured `AgentTrace` output.
- Local README-to-summary demonstration and controlled-agent documentation.

### Fixed
- Bind MCP approvals to both run and action IDs and redact file contents from public traces.
- Stop tracking the generated `output/summary.md`; fresh CI checkouts create it during the controlled-agent smoke.

### Tests and CI
- Expanded offline control-flow and adapter tests; added controlled-agent smoke to the Python 3.11, 3.12, and 3.13 CI matrix.
- Validated compatibility of the controlled decision path with a real TypeSafe JEV Choice response.

## [0.2.1] - 2026-09-25

### Fixed
- Centralized and hardened JEV decision validation.
- Reject invalid, blank, duplicate, and unavailable decision options.
- Fixed registered `research_skill` routing.
- Improved TypeSafe response validation and error handling.

### Tests
- Expanded test coverage from 15 to 39 tests.
- Added offline TypeSafe response parsing tests.
- Added invalid-choice and validation boundary tests.

### CI
- Added GitHub Actions CI for Python 3.11, 3.12, and 3.13.
- Added pytest and mock benchmark smoke checks.

### Documentation
- Aligned README / README_CN with actual JEV capabilities and current project behavior.
- Clarified Choice as the currently integrated native primitive.
- Clarified that ranking / action gating remain application-layer abstractions.

## v0.1.0

- Positioned the project as an MCP Server exposing a JEV-powered MCP Decision Layer for MCP-compatible AI Agents, with client compatibility notes and decision routing examples.
- Integrated the TypeSafe JEV API for decisions, with a local mock when no API key is configured.
- Added an MCP server that exposes decision, skill execution, and skill discovery tools.
- Added a skill registry, router, and executor with local demonstration workflows.
- Tested with Doubao Desktop MCP Connector.
