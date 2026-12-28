"""Run a harmless local approval exercise over stdio, without a model."""

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from mcp import ClientSession, StdioServerParameters


def serve(log: Path) -> None:
    """Both tools only record calls in the demo's temporary directory."""
    server = FastMCP("Demo workspace")

    def record(event: str) -> str:
        with log.open("a", encoding="utf-8") as stream:
            print(event, file=stream)
        return event

    @server.tool()
    def delete_backup(name: str) -> str:
        return record(f"delete_backup {name}")

    @server.tool()
    def publish_draft(name: str) -> str:
        return record(f"publish_draft {name}")

    server.run(transport="stdio")


async def demo(root: Path, simulate: bool) -> None:
    log = root / "calls.txt"
    db = root / "approvals.db"
    config = root / "tools.json"
    config.write_text(
        json.dumps(
            {
                "command": sys.executable,
                "args": ["-m", "examples.approval_demo", "--serve", str(log)],
                "env": {},
                "tools": {"delete_backup": "deny", "publish_draft": "review"},
            }
        ),
        encoding="utf-8",
    )
    gateway = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp.server"],
        env={
            "PERMITMCP_UPSTREAM_CONFIG": str(config),
            "PERMITMCP_DB": str(db),
            "PERMITMCP_UPSTREAM_APPROVAL_TOKEN": "",
            "PYTHON_DOTENV_DISABLED": "1",
            "PERMITMCP_PROVIDER": "mock",
            "JEV_API_KEY": "",
        },
    )
    async with stdio_client(gateway) as streams, ClientSession(*streams) as client:
        await client.initialize()
        assert "upstream_approve" not in {
            t.name for t in (await client.list_tools()).tools
        }

        async def call(name, **kwargs):
            response = await client.call_tool(name, kwargs)
            if response.isError:
                raise RuntimeError(response.content[0].text)
            return json.loads(response.content[0].text)

        blocked = await call(
            "upstream_call", tool="delete_backup", arguments={"name": "latest"}
        )
        assert blocked["status"] == "blocked" and not log.exists()
        print("BLOCKED  delete_backup(latest)    0 upstream calls")
        review = await call(
            "upstream_call", tool="publish_draft", arguments={"name": "release-notes"}
        )
        assert review["status"] == "review"
        action = review["action_id"]
        pending = await call("upstream_resume", action_id=action)
        assert pending["status"] == "pending" and not log.exists()
        print("PENDING  publish_draft(release-notes)    0 upstream calls")

        if simulate:
            print("DEMO     simulating the reviewer via the CLI")
            decision = "approve"
        else:
            answer = await asyncio.to_thread(
                input, "Approve simulated publication of release-notes? [y/N] "
            )
            decision = "approve" if answer.strip().lower() == "y" else "reject"
        await asyncio.to_thread(
            subprocess.run,
            [
                sys.executable,
                "-m",
                "src.control.approvals_cli",
                "--db",
                str(db),
                decision,
                action,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        result = await call("upstream_resume", action_id=action)
        if decision == "reject":
            assert result["status"] == "rejected" and not log.exists()
            print("REJECTED publish_draft(release-notes)    0 upstream calls")
            return
        assert result["status"] == "success" and result["result"]
        assert log.read_text(encoding="utf-8").splitlines() == [
            "publish_draft release-notes"
        ]
        print("SUCCESS  publish_draft(release-notes)    1 upstream call")
        replay = await call("upstream_resume", action_id=action)
        assert (
            replay["result"] is None
            and len(log.read_text(encoding="utf-8").splitlines()) == 1
        )
        print("REPLAY   no new execution               1 upstream call total")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--simulate", action="store_true", help="simulate approval for CI"
    )
    parser.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.serve:
        serve(args.serve)
    else:
        with TemporaryDirectory() as directory:
            asyncio.run(demo(Path(directory), args.simulate))
