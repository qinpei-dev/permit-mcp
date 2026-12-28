# PermitMCP

<!-- mcp-name: io.github.qinpei-dev/permit-mcp -->

![PermitMCP — JEV decisions and human approvals](docs/jev-preview.png)

[English](README.md) · [中文](README_CN.md) · [v0.7.0](https://github.com/qinpei-dev/permit-mcp/releases/tag/v0.7.0)

**JEV picks a skill or judges a proposed action. PermitMCP controls execution.** An MCP agent can ask JEV to choose among registered skills or assess a local file operation. A model cannot override a mandatory review or a denial.

## Same file, different confidence

Use Python 3.11+ in a fresh virtual environment. The showcase uses simulated JEV responses, real policy checks and disposable files. No API key is required.

```bash
git clone https://github.com/qinpei-dev/permit-mcp.git
cd permit-mcp
python -m pip install -r requirements.txt
python -m examples.showcase
```

| Proposed action | Policy | JEV (simulated) | Outcome |
| --- | --- | --- | --- |
| Read README | Pass | Allow at 0.90 | Issue a one-use permit and read |
| Propose the same read | Pass | Allow at 0.35 | Below 0.50, wait for approval |
| Overwrite an existing file | Review | Skipped | Write only after approval |
| Read outside the workspace | Deny | Skipped | Block before execution |

[Verified terminal output](docs/assets/showcase/controlled-agent-showcase.txt) · [Control flow](docs/controlled-agent.md)

## Choose a decision model

Set these variables in the server process. Keep credentials private. The default `auto` mode uses TypeSafe when a JEV key is present and runs offline otherwise. Providers never fail over to each other.

| `PERMITMCP_PROVIDER` | Model and settings |
| --- | --- |
| `jev` | Supply `JEV_API_KEY`. Use the default `jev-latest` or [pin a version](https://typesafe.ai/blog/jev-1-16) with `JEV_MODEL=jev-1.16.0` |
| `celeris` | Supply a separate `CELERIS_API_KEY` for [Celeris 1.1 Decision](https://docs.celeris.ai/decisions) |
| `gemini` | Supply `GEMINI_API_KEY` for [Gemini Decision 2](https://ai.google.dev/gemini-api/docs/decisions#choice) text Choice |
| `mock` | Force offline routing and policy-only local file control |

Run `python -m examples.real_jev_demo` from the checkout to see the configured model and one routing result. Explicit hosted modes require the matching key. The [When2Call comparison](benchmark/when2call.md) separates third-party results from local API runs. The Gemini adapter requires this checkout and is absent from v0.7.0.

- `jev_decide` returns a choice and confidence. `agent_run` selects and runs a local skill. Hosted routing sends task text and options to the selected provider.
- `controlled_agent_run` asks for a model judgment only after local policy passes. Paths and write lengths are visible to the provider. Write contents are withheld. Low-confidence allows require review via `approve_action`.
- `upstream_call` uses local rules and independent review for third-party tools. It sends no upstream arguments to a model.

## Try a blocked deletion

Use Python 3.11+ in a fresh virtual environment. The [demo](examples/approval_demo.py) starts a real stdio gateway and a simulated workspace. Its tools only record calls in a temporary directory. Nothing is deleted or published.

```bash
python -m examples.approval_demo
```

Press **y** to approve the draft, or **Enter** to reject it. The demo runs the reviewer CLI for you and checks the upstream call count.

```text
BLOCKED  delete_backup(latest)    0 upstream calls
PENDING  publish_draft(release-notes)    0 upstream calls
Approve simulated publication of release-notes? [y/N] y
SUCCESS  publish_draft(release-notes)    1 upstream call
REPLAY   no new execution               1 upstream call total
```

## Connect your own server

```bash
python -m pip install .
```

1. Select tools from **one trusted local stdio server** in a [configuration file](examples/time-server.json.example). Choose `allow`, `review` or `deny` for each. Unknown tools and invalid arguments are blocked.
2. Start `permit-mcp` from your MCP host with `PERMITMCP_UPSTREAM_CONFIG` and `PERMITMCP_DB` set to absolute paths. Leave `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` unset to keep upstream approval out of the agent session.
3. The agent submits a call with `upstream_call`. For a review, inspect the saved arguments in another terminal with `permit-mcp-approvals --db DB_PATH list`. Approve or reject the action ID. The agent can then call `upstream_resume` with that ID.

[Step-by-step setup and CLI commands](docs/external-upstream.md) · [What changed in v0.7.0](CHANGELOG.md)

## Limits

SQLite keeps requests across restarts. Pending and approved requests expire one hour after creation. Resuming an approved action checks policy again and executes at most once. An interrupted execution is never retried automatically.

Keep the database private. It contains the proposed arguments. An agent with shell access as the reviewer could invoke the CLI itself. Use separate permissions when isolation matters. PermitMCP does not sandbox upstream code or control calls made directly to the upstream server. It targets local, single-user use.

[Earlier demos, optional JEV routing and HTTP API](docs/legacy.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
