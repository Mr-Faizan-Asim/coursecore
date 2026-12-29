"""Liveness / readiness probes used by Docker, Kubernetes and load balancers."""

import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class LivenessView(APIView):
    """The process is up and able to serve HTTP."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(tags=["health"], responses={200: dict})
    def get(self, request):
        return Response({"status": "ok", "version": settings.APP_VERSION})


class ReadinessView(APIView):
    """All hard dependencies (database, cache) are reachable."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(tags=["health"], responses={200: dict, 503: dict})
    def get(self, request):
        checks: dict[str, dict] = {}
        healthy = True

        start = time.perf_counter()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            checks["database"] = {"ok": True, "vendor": connection.vendor}
        except Exception as exc:  # pragma: no cover - exercised only when DB is down
            logger.warning("Readiness: database check failed: %s", exc)
            checks["database"] = {"ok": False, "error": exc.__class__.__name__}
            healthy = False
        checks["database"]["latency_ms"] = round((time.perf_counter() - start) * 1000, 1)

        start = time.perf_counter()
        try:
            cache.set("readiness-probe", "1", timeout=5)
            ok = cache.get("readiness-probe") == "1"
            checks["cache"] = {"ok": ok}
            healthy = healthy and ok
        except Exception as exc:  # pragma: no cover
            logger.warning("Readiness: cache check failed: %s", exc)
            checks["cache"] = {"ok": False, "error": exc.__class__.__name__}
            healthy = False
        checks["cache"]["latency_ms"] = round((time.perf_counter() - start) * 1000, 1)

        checks["ai"] = {"ok": True, "provider": settings.AI_PROVIDER}

        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=200 if healthy else 503,
        )
