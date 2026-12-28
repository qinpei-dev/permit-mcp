import os
from abc import ABC, abstractmethod

from dotenv import load_dotenv

from ..core.models import DecisionRequest, DecisionResult


class JEVClient(ABC):
    """Common interface and environment-aware factory for JEV clients."""

    provider = "jev"

    @classmethod
    def from_env(cls) -> "JEVClient":
        """Keep legacy auto mode. Explicit hosted providers require their own key."""
        load_dotenv()
        provider = os.getenv("PERMITMCP_PROVIDER", "auto").strip().lower()
        if provider == "gemini":
            from .typesafe import GeminiDecisionClient

            return GeminiDecisionClient(os.getenv("GEMINI_API_KEY", ""))
        if provider == "celeris":
            from .typesafe import CelerisClient

            return CelerisClient(os.getenv("CELERIS_API_KEY", ""))
        if provider not in {"auto", "jev", "mock"}:
            raise ValueError("PERMITMCP_PROVIDER must be auto, jev, celeris, gemini or mock")
        api_key = os.getenv("JEV_API_KEY", "").strip() if provider != "mock" else ""
        if api_key or provider == "jev":
            from .typesafe import TypeSafeJEVClient

            return TypeSafeJEVClient(api_key, model=os.getenv("JEV_MODEL", "jev-latest"))

        from .mock import MockJEVClient

        return MockJEVClient()

    @abstractmethod
    async def decide(self, request: DecisionRequest) -> DecisionResult:
        """Choose one of the caller-provided options."""
