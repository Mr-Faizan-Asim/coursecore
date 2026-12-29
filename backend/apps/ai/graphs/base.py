"""Shared helpers for LangGraph agent graphs."""

from __future__ import annotations

import logging
import operator
from collections.abc import Callable
from functools import wraps
from time import perf_counter
from typing import Annotated, Any

logger = logging.getLogger(__name__)

# Reducer: every node appends its own trace entry; LangGraph concatenates them.
Trace = Annotated[list[dict], operator.add]


def traced(name: str, label: str) -> Callable:
    """Decorate a node so it records timing and an optional ``_detail`` message.

    Nodes may return ``{"_detail": "..."}`` alongside their state update; the
    detail is moved into the run trace shown to users in the AI Studio UI.
    """

    def decorator(fn: Callable[[dict], dict | None]) -> Callable[[dict], dict]:
        @wraps(fn)
        def wrapper(state: dict) -> dict[str, Any]:
            start = perf_counter()
            update = dict(fn(state) or {})
            elapsed = round((perf_counter() - start) * 1000, 1)
            entry = {
                "node": name,
                "label": label,
                "detail": update.pop("_detail", ""),
                "ms": elapsed,
            }
            logger.debug("graph node %s finished in %sms", name, elapsed)
            update["trace"] = [entry]
            return update

        return wrapper

    return decorator
