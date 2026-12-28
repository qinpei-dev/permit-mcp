# Connect a local stdio server · v0.7.0

## Install

In a Python 3.11+ virtual environment, install the gateway and a separate time server.

```bash
python -m pip install "git+https://github.com/qinpei-dev/permit-mcp.git@v0.7.0"
python -m pip install mcp-server-time==2026.8.18
```

Save [time-server.json.example](../examples/time-server.json.example) as a private JSON file. Replace `command` with the absolute path printed by `python -c "import sys; print(sys.executable)"`. On Windows use forward slashes in JSON paths. Only the operator chooses the executable, arguments and tool rules. The upstream config's `env` maps variable names to existing local environment variable names. This example needs none.

## Configure the MCP host

Replace both placeholders with absolute paths. Use a private database per upstream, in a directory you can write to. If the host cannot find `permit-mcp`, specify the absolute path to the installed executable. Leave `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` unset.

```json
{
  "mcpServers": {
    "permit-mcp": {
      "command": "permit-mcp",
      "args": [],
      "env": {
        "PERMITMCP_UPSTREAM_CONFIG": "ABSOLUTE_CONFIG_PATH",
        "PERMITMCP_DB": "ABSOLUTE_DB_PATH"
      }
    }
  }
}
```

## Exercise the policy

1. Call `upstream_tools` to discover the selected tools.
2. Call `upstream_call` with `{"tool":"get_current_time","arguments":{"timezone":"UTC"}}`. The rule is `allow`, so the time server runs immediately.
3. Call `upstream_call` with the following input. The `review` rule returns an `action_id` before the time server executes the conversion.

```json
{"tool":"convert_time","arguments":{"source_timezone":"UTC","time":"12:00","target_timezone":"Asia/Shanghai"}}
```

In a separate terminal, inspect the proposed arguments before approving. Substitute the database path and the returned ID. To refuse, replace `approve` with `reject`.

```bash
permit-mcp-approvals --db ABSOLUTE_DB_PATH list
permit-mcp-approvals --db ABSOLUTE_DB_PATH approve ACTION_ID
permit-mcp-approvals --db ABSOLUTE_DB_PATH log
```

Call `upstream_resume` with `{"action_id":"ACTION_ID"}`. Only an approved request can execute. A second resume after success returns the saved status with a null result. Check the log again to see the execution event. Change a tool rule to `deny` and restart the gateway to block that tool entirely.

## Scope and alternatives

- The gateway validates discovered schemas and rechecks policy before execution. Each in-memory execution permit binds one proposal and expires after one minute by default. SQLite stores requests including arguments. Audit entries contain the argument digest. Pending and approved requests expire one hour after creation.
- The local host and upstream must be trusted. Schema checks cannot establish whether a tool is safe. The agent must not have direct access to the upstream, reviewer shell or database if these controls are to be effective. Remote HTTP upstreams and shared multi-user deployments are unsupported.
- For compatibility, setting `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` exposes `upstream_approve` to the host. The holder of that secret can approve and execute a pending action. Without a database, this mode loses requests on restart. Without either setting, configured startup fails.
- To try a single call interactively, run `permit-mcp-upstream --config PRIVATE_CONFIG_PATH --tool get_current_time --arguments '{"timezone":"UTC"}'`.
- From the checkout, install `requirements.txt` and the time server above, then run `python -m pytest -q tests/test_configured_upstream.py tests/test_approvals.py`. The independent process tests skip when the time server is missing.
