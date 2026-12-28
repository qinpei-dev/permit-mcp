"""Offline System One contracts and source attribution through permit issuance."""

import asyncio
import json

import httpx
import pytest

from src.control.controller import DecisionController
from src.control.models import ActionProposal
from src.control.permits import ExecutionPermitAuthority, PermitError
from src.control.policy import DeterministicPolicy
from src.core.decision import DecisionEngine
from src.core.models import DecisionRequest
from src.jev.client import JEVClient
from src.jev.mock import MockJEVClient


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    monkeypatch.setattr("src.jev.client.load_dotenv", lambda: None)
    for key in (
        "PERMITMCP_PROVIDER",
        "JEV_MODEL",
        "JEV_API_KEY",
        "CELERIS_API_KEY",
        "GEMINI_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)


def test_auto_never_selects_celeris(monkeypatch):
    monkeypatch.setenv("CELERIS_API_KEY", "test-celeris")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    assert isinstance(JEVClient.from_env(), MockJEVClient)
    monkeypatch.setenv("JEV_API_KEY", "test-jev")
    assert JEVClient.from_env().model == "jev-latest"
    monkeypatch.setenv("PERMITMCP_PROVIDER", "mock")
    assert isinstance(JEVClient.from_env(), MockJEVClient)


@pytest.mark.parametrize("provider", ["jev", "celeris", "gemini", "unknown"])
def test_explicit_provider_never_falls_back(monkeypatch, provider):
    monkeypatch.setenv("PERMITMCP_PROVIDER", provider)
    monkeypatch.setenv(
        "JEV_API_KEY" if provider != "jev" else "CELERIS_API_KEY", "other"
    )
    with pytest.raises(ValueError):
        JEVClient.from_env()


def test_wrong_model_family_is_rejected(monkeypatch):
    monkeypatch.setenv("JEV_API_KEY", "test-jev")
    monkeypatch.setenv("JEV_MODEL", "celeris-1.1-decision")
    with pytest.raises(ValueError, match="JEV_MODEL"):
        JEVClient.from_env()


@pytest.mark.parametrize(
    "provider,model,url",
    [
        (
            "gemini",
            "gemini-decision-2",
            "https://generativelanguage.googleapis.com/v1beta/decisions",
        ),
        ("jev", "jev-1.16.0", "https://api.typesafe.ai/v1/systemone"),
        (
            "celeris",
            "celeris-1.1-decision",
            "https://inference.celeris.ai/celeris-1-decision/v1/systemone",
        ),
    ],
)
def test_choice_contract_and_approval_source(
    monkeypatch, tmp_path, provider, model, url
):
    monkeypatch.setenv("PERMITMCP_PROVIDER", provider)
    monkeypatch.setenv("JEV_MODEL", "jev-1.16.0")
    monkeypatch.setenv("JEV_API_KEY", "test-jev")
    monkeypatch.setenv("CELERIS_API_KEY", "test-celeris")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    calls = []

    def handle(request):
        calls.append(str(request.url))
        assert str(request.url) == url
        body = json.loads(request.content)
        if provider == "gemini":
            assert request.headers["x-goog-api-key"] == "test-gemini"
            assert "Authorization" not in request.headers and "state" not in body
            state = body["input"]
        else:
            assert request.headers["Authorization"] == f"Bearer test-{provider}"
            assert "x-goog-api-key" not in request.headers and "input" not in body
            state = body["state"]
        assert body["model"] == model
        assert set(body["questions"]["agent"]["criteria"]) == {
            "allow",
            "review",
            "deny",
        }
        assert "private contents" not in state
        return httpx.Response(
            200,
            json={
                "answers": {
                    "agent": {
                        "type": "choice",
                        "choice": "allow",
                        "confidence": 0.91,
                        "probabilities": {"allow": 0.94, "review": 0.04, "deny": 0.02},
                    }
                }
            },
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: client(transport=httpx.MockTransport(handle), **kw),
    )
    controller = DecisionController(
        DecisionEngine(JEVClient.from_env()), DeterministicPolicy(tmp_path)
    )
    action = ActionProposal(
        tool="write_file",
        arguments={"path": "output/new.txt", "content": "private contents"},
        description="write",
    )
    _, decision = asyncio.run(controller.decide(action))
    assert decision.source == provider
    authority = ExecutionPermitAuthority()
    with pytest.raises(PermitError):
        authority.issue(action, decision, "jev" if provider != "jev" else "celeris")
    authority.consume(action, authority.issue(action, decision, provider))
    forbidden = ActionProposal(
        tool="read_file", arguments={"path": "../outside"}, description="blocked"
    )
    _, denied = asyncio.run(controller.decide(forbidden))
    assert denied.source == "policy" and denied.outcome.value == "deny"
    assert calls == [url]


@pytest.mark.parametrize(
    "options", [["only"], ["a", "b " * 65], ["a", "b\tvalue"], ["a", " b"]]
)
def test_invalid_gemini_choices_stop_locally(monkeypatch, options):
    monkeypatch.setenv("PERMITMCP_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: pytest.fail("unexpected model request")
    )
    with pytest.raises(ValueError, match="Gemini Decision"):
        asyncio.run(
            JEVClient.from_env().decide(
                DecisionRequest(task="Pick one", options=options)
            )
        )
