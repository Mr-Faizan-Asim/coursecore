"""Request-scoped logging context.

A request id is stored in a ``ContextVar`` by :class:`RequestIDMiddleware` and
injected into every log record by :class:`RequestIDFilter`, so log lines from
one request (including Celery tasks that receive the id) can be correlated.
"""

import logging
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    return request_id_var.get()


class RequestIDFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True
