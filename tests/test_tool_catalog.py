"""Test the actual FastMCP catalog and local review lifecycle without hosted calls."""

import asyncio
import json
import sys

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from src.jev.mock import MockJEVClient
from src.mcp.tools import create_mcp_server


def test_discovery_metadata_and_constraints(monkeypatch, tmp_path):
    config = tmp_path / "upstream.json"
    config.write_text(
        json.dumps(
            {
                "command": sys.executable,
                "args": ["-m", "src.upstream.sample_server"],
                "env": {},
                "tools": {"read_sample": "review"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PERMITMCP_UPSTREAM_CONFIG", str(config))
    monkeypatch.setenv("PERMITMCP_UPSTREAM_APPROVAL_TOKEN", "local-test")
    monkeypatch.delenv("PERMITMCP_DB", raising=False)
    server = create_mcp_server(MockJEVClient(), tmp_path)
    catalog = {t.name: t for t in asyncio.run(server.list_tools())}
    assert len(catalog) == 13
    for tool in catalog.values():
        assert tool.description and tool.annotations is not None
        assert tool.annotations.readOnlyHint is not None
        assert tool.annotations.openWorldHint is not None
        for param in tool.inputSchema["properties"].values():
            assert param.get("description"), tool.name
    assert catalog["jev_decide"].annotations.readOnlyHint
    assert catalog["approve_action"].annotations.destructiveHint
    assert not catalog["get_action_status"].annotations.openWorldHint
    assert catalog["jev_decide"].inputSchema["properties"]["options"]["maxItems"] == 255
    steps = catalog["controlled_agent_run"].inputSchema["properties"]["max_steps"]
    assert (steps["minimum"], steps["maximum"], steps["default"]) == (1, 20, 5)
    assert set(catalog["jev_decide"].outputSchema["properties"]) == {
        "decision",
        "confidence",
    }


def test_rejection_consumes_only_matching_local_review(tmp_path):
    (tmp_path / "README.md").write_text("# Example\n\nPrivate source", encoding="utf-8")
    output = tmp_path / "output" / "summary.md"
    output.parent.mkdir()
    output.write_text("existing", encoding="utf-8")
    server = create_mcp_server(MockJEVClient(), tmp_path)

    async def call(tool_name, **args):
        return json.loads((await server.call_tool(tool_name, args))[0].text)

    async def run():
        assert (await call("get_skill", name="coding_skill"))["name"] == "coding_skill"
        with pytest.raises(ToolError, match="Unknown skill"):
            await call("get_skill", name="missing")
        first, second = [
            await call("controlled_agent_run", task="Summarize README.md")
            for _ in range(2)
        ]
        actions = (await call("list_pending_actions"))["actions"]
        assert len(actions) == 2
        assert all(set(a) == {"run_id", "action_id", "tool"} for a in actions)
        ids = {
            "action_id": first["pending_action"]["action_id"],
            "run_id": first["run_id"],
        }
        assert (await call("get_action_status", **ids))["status"] == "pending"
        with pytest.raises(ToolError, match="no pending action"):
            await call(
                "reject_action", action_id=ids["action_id"], run_id=second["run_id"]
            )
        denied = await call("reject_action", **ids)
        assert denied["status"] == "blocked"
        assert "Private source" not in json.dumps(denied)
        assert (await call("get_action_status", **ids))["status"] == "not_pending"
        assert (await call("list_pending_actions"))["actions"] == actions[1:]
        for operation in ("approve_action", "reject_action"):
            with pytest.raises(ToolError, match="no pending action"):
                await call(operation, **ids)
        assert output.read_text(encoding="utf-8") == "existing"

    asyncio.run(run())
