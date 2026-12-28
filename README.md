# PermitMCP

<!-- mcp-name: io.github.qinpei-dev/permit-mcp -->

![PermitMCP — Human approval for MCP tool calls](docs/social-preview.png)

[English](README.md) · [中文](README_CN.md) · [v0.6.0](https://github.com/qinpei-dev/permit-mcp/releases/tag/v0.6.0)

PermitMCP is a local gateway for MCP tool calls. Decide which tools an agent can use directly, which require human approval and which must never run. The gateway checks rules locally without a model or API key.

## Try a blocked deletion

Use Python 3.11+ in a fresh virtual environment. The [demo](examples/approval_demo.py) starts a real stdio gateway and a simulated workspace. Its tools only record calls in a temporary directory. Nothing is deleted or published.

```bash
git clone --branch v0.6.0 https://github.com/qinpei-dev/permit-mcp.git
cd permit-mcp
python -m pip install -r requirements.txt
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
python -m pip install "git+https://github.com/qinpei-dev/permit-mcp.git@v0.6.0"
```

1. Select tools from **one trusted local stdio server** in a [configuration file](examples/time-server.json.example). Choose `allow`, `review` or `deny` for each. Unknown tools and invalid arguments are blocked.
2. Start `permit-mcp` from your MCP host with `PERMITMCP_UPSTREAM_CONFIG` and `PERMITMCP_DB` set to absolute paths. Leave `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` unset to keep upstream approval out of the agent session.
3. The agent submits a call with `upstream_call`. For a review, inspect the saved arguments in another terminal with `permit-mcp-approvals --db DB_PATH list`. Approve or reject the action ID. The agent can then call `upstream_resume` with that ID.

[Step-by-step setup and CLI commands](docs/external-upstream.md) · [What changed in v0.6.0](CHANGELOG.md)

## Limits

SQLite keeps requests across restarts. Pending and approved requests expire one hour after creation. Resuming an approved action checks policy again and executes at most once. An interrupted execution is never retried automatically.

Keep the database private. It contains the proposed arguments. An agent with shell access as the reviewer could invoke the CLI itself. Use separate permissions when isolation matters. PermitMCP does not sandbox upstream code or control calls made directly to the upstream server. It targets local, single-user use.

[Earlier demos, optional JEV routing and HTTP API](docs/legacy.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
