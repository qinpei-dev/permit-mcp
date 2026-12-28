"""Hosted Choice clients for TypeSafe Jev, Celeris Decision and Gemini Decision."""

import unicodedata
from typing import Literal

import httpx
from pydantic import BaseModel, Field, field_validator

from ..core.models import DecisionRequest, DecisionResult
from .client import JEVClient


class _ChoiceAnswer(BaseModel):
    type: Literal["choice"]
    choice: str
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]

    @field_validator("probabilities")
    @classmethod
    def probabilities_must_be_valid(cls, value: dict[str, float]) -> dict[str, float]:
        if not value or any(
            not 0 <= probability <= 1 for probability in value.values()
        ):
            raise ValueError("probabilities must contain values between 0 and 1")
        return value


class HostedChoiceClient(JEVClient):
    """Shared Choice transport and result validation. Endpoints are fixed by provider."""

    endpoint: str
    model: str
    label: str
    key_name: str

    def __init__(self, api_key: str):
        if not api_key.strip():
            raise ValueError(f"{self.key_name} must not be empty")
        self.api_key = api_key.strip()

    input_field = "state"
    token_field = "input_tokens"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    async def decide(self, request: DecisionRequest) -> DecisionResult:
        result, _ = await self.decide_with_usage(request)
        return result

    async def decide_with_usage(
        self, request: DecisionRequest
    ) -> tuple[DecisionResult, int | None]:
        payload = {
            self.input_field: request.task,
            "model": self.model,
            "questions": {
                "agent": {
                    "type": "choice",
                    "instructions": "Choose the option that best fits the task and caller-provided criteria.",
                    "criteria": {option: option for option in request.options},
                }
            },
        }
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self.endpoint,
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()

        try:
            body = response.json()
            answer = _ChoiceAnswer.model_validate(body["answers"]["agent"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"{self.label} returned an invalid choice response"
            ) from exc

        if answer.choice not in request.options:
            raise ValueError(
                f"{self.label} returned a decision outside the allowed options"
            )
        if set(answer.probabilities) != set(request.options):
            raise ValueError(
                f"{self.label} returned probabilities outside the requested options"
            )
        if answer.probabilities[answer.choice] < max(answer.probabilities.values()):
            raise ValueError(
                f"{self.label} returned a choice inconsistent with its probabilities"
            )

        # The API returns a typed choice and probabilities, but no free-text reason.
        reason = f"{self.label} ({self.model}) selected {answer.choice} with {answer.confidence:.0%} confidence."
        alternatives = sorted(
            (
                (option, probability)
                for option, probability in answer.probabilities.items()
                if option != answer.choice
            ),
            key=lambda item: item[1],
            reverse=True,
        )
        if alternatives:
            reason += f" The next closest option was {alternatives[0][0]}."

        usage = body.get("usage")
        tokens = usage.get(self.token_field) if isinstance(usage, dict) else None
        if type(tokens) is not int or tokens < 0:
            tokens = None
        return DecisionResult(
            decision=answer.choice, confidence=answer.confidence, reason=reason
        ), tokens


class TypeSafeJEVClient(HostedChoiceClient):
    endpoint = "https://api.typesafe.ai/v1/systemone"
    label = "TypeSafe JEV"
    key_name = "JEV_API_KEY"
    model = "jev-latest"

    def __init__(self, api_key: str, model: str = "jev-latest"):
        super().__init__(api_key)
        self.model = model.strip()
        if (
            not self.model.startswith("jev-")
            or len(self.model.split()) != 1
            or self.model == "jev-"
        ):
            raise ValueError("JEV_MODEL must be a Jev model ID such as jev-1.16.0")


class CelerisClient(HostedChoiceClient):
    provider = "celeris"
    endpoint = "https://inference.celeris.ai/celeris-1-decision/v1/systemone"
    label = "Celeris"
    key_name = "CELERIS_API_KEY"
    model = "celeris-1.1-decision"


class GeminiDecisionClient(HostedChoiceClient):
    """Text Choice via the Google Decisions API, separate from generateContent."""

    provider = "gemini"
    endpoint = "https://generativelanguage.googleapis.com/v1beta/decisions"
    label = "Gemini Decision"
    key_name = "GEMINI_API_KEY"
    model = "gemini-decision-2"
    input_field = "input"
    token_field = "total_input_tokens"

    def _headers(self) -> dict[str, str]:
        return {"x-goog-api-key": self.api_key}

    async def decide_with_usage(
        self, request: DecisionRequest
    ) -> tuple[DecisionResult, int | None]:
        if len(request.options) < 2:
            raise ValueError("Gemini Decision requires at least two choices")
        for option in request.options:
            if (
                len(option) > 128
                or option != option.strip()
                or any(
                    unicodedata.category(c) == "Cc" or (c.isspace() and c != " ")
                    for c in option
                )
            ):
                raise ValueError("Invalid Gemini Decision option key")
        return await super().decide_with_usage(request)
