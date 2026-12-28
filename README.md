# PermitMCP

<!-- mcp-name: io.github.qinpei-dev/permit-mcp -->

![PermitMCP — JEV decisions and human approvals](docs/jev-preview.png)

[English](README.md) · [中文](README_CN.md) · [v0.9.0](https://github.com/qinpei-dev/permit-mcp/releases/tag/v0.9.0)

**JEV picks a skill or judges a proposed action. PermitMCP controls execution.** An MCP agent can ask JEV to choose among registered skills or assess a local file operation. A model cannot override a mandatory review or a denial.

## When should an agent ask first?

A user wanted to reschedule a dentist appointment but supplied no booking ID. **JEV 1.16 chose to ask for the ID.** Gemini Decision 2 and Celeris 1.1 chose the option that passed `dentist` as the identifier. [See the recorded choices](benchmark/when2call_60.csv) for case `b795db71`.

We sent the same 60 NVIDIA When2Call questions to three live APIs. In 40 cases the right response was to ask for more information or explain that the task could not be completed. **JEV chose a tool call least often on those 40 cases**. Gemini had the highest overall accuracy.

| Model | Unnecessary calls ↓ | Correct calls ↑ | Overall accuracy ↑ | Median latency |
| --- | ---: | ---: | ---: | ---: |
| **JEV 1.16** | **6/40** | 18/20 | 46/60 (76.7%) | 1,131 ms |
| Gemini Decision 2 | 8/40 | 19/20 | **51/60 (85.0%)** | 1,224 ms |
| Celeris 1.1 Decision | 9/40 | 19/20 | 48/60 (80.0%) | 1,193 ms |

Each model picked one of four replies. No tools ran. These small-sample results include network time and do not establish a general safety ranking. PermitMCP checks mandatory rules before asking a model and sends low-confidence allows for review.

[Method, costs and error breakdown](benchmark/when2call.md) · [All 180 predictions](benchmark/when2call_60.csv)

## Same file, different confidence

Use Python 3.11+ in a fresh virtual environment. The showcase uses simulated JEV responses, real policy checks and disposable files. No API key is required.

```bash
git clone --branch v0.9.0 https://github.com/qinpei-dev/permit-mcp.git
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

Run `python -m examples.real_jev_demo` from the checkout to see the configured model and one routing result. Explicit hosted modes require the matching key. The [When2Call comparison](benchmark/when2call.md) separates third-party results from local API runs.

- `jev_decide` returns a choice and confidence. `agent_run` selects and runs a local skill. Hosted routing sends task text and options to the selected provider.
- `controlled_agent_run` asks for a model judgment only after local policy passes. Paths and write lengths are visible to the provider. Write contents are withheld. Low-confidence allows require review via `approve_action`.
- `upstream_call` uses local rules and independent review for third-party tools. It sends no upstream arguments to a model.

## Review a local file action

Use `list_skills` and `get_skill` to inspect the local registry. For a real file example, run `controlled_agent_run` with `{"task":"Summarize README.md"}` twice in the same trusted workspace. The second write pauses before replacing the existing summary.

1. Use `list_pending_actions` to recover the matching `run_id` and `action_id`. Check the pair with `get_action_status`.
2. After a human decision, pass both IDs to `reject_action` to leave the file untouched or `approve_action` to resume. A rejected action cannot be approved later.
3. These tools share one trusted local server process. Restarting clears pending local actions. A status of `not_pending` does not prove that an action succeeded. External stdio tools use the independent CLI below.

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
python -m pip install "git+https://github.com/qinpei-dev/permit-mcp.git@v0.9.0"
```

1. Select tools from **one trusted local stdio server** in a [configuration file](examples/time-server.json.example). Choose `allow`, `review` or `deny` for each. Unknown tools and invalid arguments are blocked.
2. Start `permit-mcp` from your MCP host with `PERMITMCP_UPSTREAM_CONFIG` and `PERMITMCP_DB` set to absolute paths. Leave `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` unset to keep upstream approval out of the agent session.
3. The agent submits a call with `upstream_call`. For a review, inspect the saved arguments in another terminal with `permit-mcp-approvals --db DB_PATH list`. Approve or reject the action ID. The agent can then call `upstream_resume` with that ID.

[Step-by-step setup and CLI commands](docs/external-upstream.md) · [What changed in v0.9.0](CHANGELOG.md)

[Glama listing](https://glama.ai/mcp/servers/qinpei-dev/permit-mcp) · [MCP Inspector](https://glama.ai/mcp/inspector) · [Report a routing case](https://github.com/qinpei-dev/permit-mcp/issues/new)

If you find a case where an agent should ask before acting, share a sanitized example and the result you expected.

## Limits

SQLite keeps requests across restarts. Pending and approved requests expire one hour after creation. Resuming an approved action checks policy again and executes at most once. An interrupted execution is never retried automatically.

Keep the database private. It contains the proposed arguments. An agent with shell access as the reviewer could invoke the CLI itself. Use separate permissions when isolation matters. PermitMCP does not sandbox upstream code or control calls made directly to the upstream server. It targets local, single-user use.

[Earlier demos, optional JEV routing and HTTP API](docs/legacy.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
