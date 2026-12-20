"""Persistent approvals survive restarts, expire, and run at most once."""

import asyncio
import json
import subprocess
import sys
from datetime import timedelta

from src.control.approvals import ApprovalStore
from src.control.chain import ControlResult
from src.control.models import ActionProposal, ControlDecision, DecisionOutcome, PolicyResult, PolicyStatus


def reviewed_action():
    proposal = ActionProposal(tool="convert_time", arguments={"time": "12:00"}, description="conversion")
    decision = ControlDecision(
        action_id=proposal.action_id, proposal_digest=proposal.digest(),
        outcome=DecisionOutcome.REVIEW, reason="configured review rule", source="policy",
    )
    return proposal, ControlResult("review", PolicyResult(status=PolicyStatus.REVIEW, reason="review"), decision)


def test_approval_survives_restart_and_is_claimed_once(tmp_path):
    path = tmp_path / "approvals.db"
    proposal, reviewed = reviewed_action()
    ApprovalStore(path).add(proposal, reviewed)

    assert ApprovalStore(path).claim(proposal.action_id, "approved") is None
    assert ApprovalStore(path).review(proposal.action_id, True)
    first, second = ApprovalStore(path), ApprovalStore(path)
    restored, result = first.claim(proposal.action_id, "approved")
    assert restored.digest() == proposal.digest() == result.decision.proposal_digest
    assert second.claim(proposal.action_id, "approved") is None


def test_rejected_and_expired_actions_cannot_run(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    proposal, reviewed = reviewed_action()
    store.add(proposal, reviewed)
    assert store.review(proposal.action_id, False)
    assert not store.review(proposal.action_id, True)
    assert store.claim(proposal.action_id, "approved") is None

    expired = ApprovalStore(tmp_path / "expired.db", ttl=timedelta(0))
    expired.add(proposal, reviewed)
    assert expired.pending() == []
    assert not expired.review(proposal.action_id, True)
    assert expired.status(proposal.action_id) == "expired"


def test_agent_resumes_only_after_out_of_band_approval(monkeypatch, tmp_path):
    from src.jev.mock import MockJEVClient
    from src.mcp.tools import create_mcp_server

    config, db = tmp_path / "upstream.json", tmp_path / "approvals.db"
    config.write_text(json.dumps({
        "command": sys.executable, "args": ["-m", "src.upstream.sample_server"], "env": {},
        "tools": {"read_sample": "review"},
    }), encoding="utf-8")
    monkeypatch.setenv("PERMITMCP_UPSTREAM_CONFIG", str(config))
    monkeypatch.setenv("PERMITMCP_DB", str(db))
    monkeypatch.delenv("PERMITMCP_UPSTREAM_APPROVAL_TOKEN", raising=False)

    async def call(server, name, arguments):
        return json.loads((await server.call_tool(name, arguments))[0].text)

    async def run():
        server = create_mcp_server(MockJEVClient(), tmp_path)
        assert "upstream_approve" not in {tool.name for tool in await server.list_tools()}
        review = await call(server, "upstream_call", {"tool": "read_sample", "arguments": SAMPLE_ARGUMENTS})
        action_id = review["action_id"]
        assert review["status"] == "review"
        assert (await call(server, "upstream_resume", {"action_id": action_id}))["status"] == "pending"

        subprocess.run([sys.executable, "-m", "src.control.approvals_cli", "--db", str(db), "approve", action_id], check=True)

        restarted = create_mcp_server(MockJEVClient(), tmp_path)
        assert (await call(restarted, "upstream_resume", {"action_id": action_id}))["status"] == "success"
        replay = await call(restarted, "upstream_resume", {"action_id": action_id})
        assert replay == {"status": "success", "result": None, "error": None}

    asyncio.run(run())
    events = [item["event"] for item in ApprovalStore(db).audit()]
    assert events == ["review", "approved", "success"]


SAMPLE_ARGUMENTS = {"sample_id": "greeting"}
