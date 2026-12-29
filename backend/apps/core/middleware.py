import logging
import re
import time
import uuid

from .logging import request_id_var

logger = logging.getLogger("apps.access")

_SAFE_ID = re.compile(r"^[A-Za-z0-9\-_.]{1,64}$")
_QUIET_PATHS = ("/api/health/", "/metrics", "/static/")


class RequestIDMiddleware:
    """Attach a request id (from ``X-Request-ID`` or freshly generated) to each request."""

    header = "HTTP_X_REQUEST_ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get(self.header, "")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        request.request_id = request_id
        token = request_id_var.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id_var.reset(token)
        response["X-Request-ID"] = request_id
        return response


class AccessLogMiddleware:
    """Emit one structured log line per request with status and latency."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        if not request.path.startswith(_QUIET_PATHS):
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
            user = getattr(request, "user", None)
            logger.info(
                "%s %s %s %sms",
                request.method,
                request.path,
                response.status_code,
                duration_ms,
                extra={
                    "method": request.method,
                    "path": request.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                    "user_id": getattr(user, "id", None),
                },
            )
        return response
