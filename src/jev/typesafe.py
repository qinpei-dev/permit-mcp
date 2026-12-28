"""System One Choice clients for TypeSafe Jev and Celeris Decision."""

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
        if not value or any(not 0 <= probability <= 1 for probability in value.values()):
            raise ValueError("probabilities must contain values between 0 and 1")
        return value


class _SystemOneClient(JEVClient):
    """Shared System One Choice transport. Endpoints are fixed by provider."""

    endpoint: str
    model: str
    label: str
    key_name: str

    def __init__(self, api_key: str):
        if not api_key.strip():
            raise ValueError(f"{self.key_name} must not be empty")
        self.api_key = api_key.strip()

    async def decide(self, request: DecisionRequest) -> DecisionResult:
        payload = {
            "state": request.task,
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
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()

        try:
            body = response.json()
            answer = _ChoiceAnswer.model_validate(body["answers"]["agent"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{self.label} returned an invalid choice response") from exc

        if answer.choice not in request.options:
            raise ValueError(f"{self.label} returned a decision outside the allowed options")
        if set(answer.probabilities) != set(request.options):
            raise ValueError(f"{self.label} returned probabilities outside the requested options")
        if answer.probabilities[answer.choice] < max(answer.probabilities.values()):
            raise ValueError(f"{self.label} returned a choice inconsistent with its probabilities")

        # The API returns a typed choice and probabilities, but no free-text reason.
        reason = f"{self.label} ({self.model}) selected {answer.choice} with {answer.confidence:.0%} confidence."
        alternatives = sorted(
            ((option, probability) for option, probability in answer.probabilities.items() if option != answer.choice),
            key=lambda item: item[1],
            reverse=True,
        )
        if alternatives:
            reason += f" The next closest option was {alternatives[0][0]}."

        return DecisionResult(decision=answer.choice, confidence=answer.confidence, reason=reason)


class TypeSafeJEVClient(_SystemOneClient):
    endpoint = "https://api.typesafe.ai/v1/systemone"
    label = "TypeSafe JEV"
    key_name = "JEV_API_KEY"
    model = "jev-latest"

    def __init__(self, api_key: str, model: str = "jev-latest"):
        super().__init__(api_key)
        self.model = model.strip()
        if not self.model.startswith("jev-") or len(self.model.split()) != 1 or self.model == "jev-":
            raise ValueError("JEV_MODEL must be a Jev model ID such as jev-1.16.0")


class CelerisClient(_SystemOneClient):
    provider = "celeris"
    endpoint = "https://inference.celeris.ai/celeris-1-decision/v1/systemone"
    label = "Celeris"
    key_name = "CELERIS_API_KEY"
    model = "celeris-1.1-decision"
