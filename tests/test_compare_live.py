"""No network or real credentials used in these tests."""

import asyncio
import json

import httpx
import pytest

from benchmark.compare_live import LABELS, compare, sample, summarize
from src.jev.typesafe import CelerisClient, GeminiDecisionClient, TypeSafeJEVClient


def cases():
    return sample(
        [
            {
                "uuid": str(i),
                "question": "Select a response",
                "tools": [],
                "answers": {
                    name: f"option {j}" for j, name in enumerate((*LABELS, "direct"))
                },
                "correct_answer": label,
            }
            for i, label in enumerate(LABELS)
        ],
        1,
    )


def test_balanced_and_blind():
    selected = cases()
    assert selected == cases()
    assert {case[-1] for case in selected} == set(LABELS)
    for _, request, mapping, _ in selected:
        assert request.options == list("ABCD")
        assert set(mapping.values()) == {*LABELS, "direct"}
        assert not any(label in request.task for label in LABELS)


@pytest.mark.parametrize("fail", [True, False])
def test_same_prompts_rotation_usage_and_early_stop(monkeypatch, tmp_path, fail):
    requests = []
    selected = cases()
    correct = {
        r.task: next(k for k, v in mapping.items() if v == label)
        for _, r, mapping, label in selected
    }

    def handle(request):
        body = json.loads(request.content)
        prompt = body.get("input", body.get("state"))
        requests.append((body["model"], prompt))
        if fail and len(requests) == 2:
            return httpx.Response(429, text="private provider response")
        key = "total_input_tokens" if "input" in body else "input_tokens"
        answer = correct[prompt]
        return httpx.Response(
            200,
            json={
                "usage": {key: 100},
                "answers": {
                    "agent": {
                        "type": "choice",
                        "choice": answer,
                        "confidence": 1,
                        "probabilities": {k: float(k == answer) for k in "ABCD"},
                    }
                },
            },
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: client(transport=httpx.MockTransport(handle), **kw),
    )
    clients = [
        GeminiDecisionClient("fake"),
        TypeSafeJEVClient("fake", "jev-1.16.0"),
        CelerisClient("fake"),
    ]
    dest = tmp_path / "run"
    report = asyncio.run(compare(selected, clients, dest))
    assert report["complete"] == (not fail)
    assert len(requests) == (3 if fail else 9)
    assert len({p for _, p in requests[:3]}) == 1
    assert "private provider response" not in (dest / "responses.jsonl").read_text(
        encoding="utf-8"
    )
    if fail:
        assert report["scores"]["jev"]["errors"] == {"HTTP 429": 1}
        assert report["scores"]["jev"]["accuracy"] is None
    else:
        assert len({name for name, _ in requests[::3]}) == 3
        for score in report["scores"].values():
            assert score["successful_input_tokens"] == 300 and score["accuracy"] == 1
        assert report["scores"]["gemini"]["successful_list_usd"] == pytest.approx(
            0.00003
        )


def test_missing_usage_and_errors_do_not_count_as_free_or_correct():
    rows = [
        {"ms": 1, "expected": "a", "prediction": "a", "input_tokens": None},
        {"ms": 100, "expected": "b", "prediction": "a", "input_tokens": 20},
        {"ms": 3, "error": "HTTP 500"},
    ]
    score = summarize(rows)
    assert score["successful_list_usd"] is None
    assert score["accuracy"] == 0.5 and score["correct_per_attempt"] == pytest.approx(
        1 / 3
    )
    assert score["p50_ms"] == 50.5 and score["p95_ms"] == 100
