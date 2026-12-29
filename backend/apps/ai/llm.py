"""Provider-agnostic LLM access for the LangGraph agents.

``LLMService`` wraps a LangChain chat model (OpenAI or Anthropic) and exposes
two calls used by graph nodes:

* :meth:`LLMService.structured` — returns a validated Pydantic object
* :meth:`LLMService.text` — returns free text

Each call takes a ``fallback`` callable. In ``offline`` mode the fallback is the
implementation (a deterministic engine, see :mod:`apps.ai.offline`); in online
mode it is used only if the provider errors and ``AI_FALLBACK_ON_ERROR`` is on.
This keeps the platform fully functional without API keys (CI, local dev,
demos) while giving real LLM quality in production.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import TypeVar

from django.conf import settings
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODELS = {
    "openai": "gpt-4.1-mini",
    "anthropic": "claude-haiku-5-5",
}
SUPPORTED_PROVIDERS = ("offline", "openai", "anthropic")


class LLMUnavailable(RuntimeError):
    """Raised when a provider call fails and fallback is disabled."""


class LLMService:
    def __init__(self, provider: str | None = None, model: str | None = None, chat_model=None):
        self.provider = (provider or settings.AI_PROVIDER or "offline").lower()
        if self.provider not in SUPPORTED_PROVIDERS:
            logger.warning("Unknown AI_PROVIDER %r — using offline engine", self.provider)
            self.provider = "offline"
        self.model = model or settings.AI_MODEL or DEFAULT_MODELS.get(self.provider, "offline")
        self._chat_model = chat_model
        self.calls = 0
        self.fallbacks = 0

    # -- introspection ---------------------------------------------------------------

    @property
    def is_offline(self) -> bool:
        return self.provider == "offline" and self._chat_model is None

    def describe(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model if not self.is_offline else "coursecore-offline-v1",
            "offline": self.is_offline,
        }

    # -- model construction ------------------------------------------------------------

    def chat_model(self):
        if self._chat_model is not None:
            return self._chat_model
        common = {
            "model": self.model,
            "temperature": settings.AI_TEMPERATURE,
            "timeout": settings.AI_REQUEST_TIMEOUT,
            "max_retries": 2,
        }
        if self.provider == "openai":
            from langchain_openai import ChatOpenAI

            self._chat_model = ChatOpenAI(api_key=settings.OPENAI_API_KEY or None, **common)
        elif self.provider == "anthropic":
            from langchain_anthropic import ChatAnthropic

            self._chat_model = ChatAnthropic(
                api_key=settings.ANTHROPIC_API_KEY or None, max_tokens=4096, **common
            )
        else:  # pragma: no cover - guarded by is_offline
            raise LLMUnavailable("No chat model for offline provider")
        return self._chat_model

    # -- calls -------------------------------------------------------------------------

    def _handle_failure(self, exc: Exception, fallback: Callable):
        self.fallbacks += 1
        logger.warning("LLM call failed (%s: %s)", exc.__class__.__name__, exc)
        if settings.AI_FALLBACK_ON_ERROR:
            return fallback()
        raise LLMUnavailable(str(exc)) from exc

    def structured(
        self, schema: type[T], *, system: str, prompt: str, fallback: Callable[[], T]
    ) -> T:
        if self.is_offline:
            return fallback()
        self.calls += 1
        try:
            runnable = self.chat_model().with_structured_output(schema)
            result = runnable.invoke([SystemMessage(content=system), HumanMessage(content=prompt)])
            if isinstance(result, dict):
                result = schema.model_validate(result)
            if not isinstance(result, schema):
                raise TypeError(f"Expected {schema.__name__}, got {type(result).__name__}")
            return result
        except Exception as exc:
            return self._handle_failure(exc, fallback)

    def text(
        self,
        *,
        system: str,
        messages: Sequence[tuple[str, str]],
        fallback: Callable[[], str],
    ) -> str:
        if self.is_offline:
            return fallback()
        self.calls += 1
        lc_messages: list[BaseMessage] = [SystemMessage(content=system)]
        for role, content in messages:
            cls = AIMessage if role == "assistant" else HumanMessage
            lc_messages.append(cls(content=content))
        try:
            response = self.chat_model().invoke(lc_messages)
            content = response.content
            if isinstance(content, list):  # Anthropic content blocks
                content = "".join(
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in content
                )
            content = str(content).strip()
            if not content:
                raise ValueError("Empty completion")
            return content
        except Exception as exc:
            return self._handle_failure(exc, fallback)


def get_llm() -> LLMService:
    return LLMService()
