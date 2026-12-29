"""Uniform JSON error envelope for every API error.

Every error response looks like::

    {
      "error": {"status": 400, "code": "invalid", "message": "...", "fields": {...}},
      "request_id": "4f1c..."
    }
"""

import logging

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .logging import get_request_id

logger = logging.getLogger(__name__)


def _first_message(data) -> str:
    if isinstance(data, str):
        return data
    if isinstance(data, list) and data:
        return _first_message(data[0])
    if isinstance(data, dict) and data:
        key, value = next(iter(data.items()))
        msg = _first_message(value)
        return msg if key in ("detail", "non_field_errors") else f"{key}: {msg}"
    return "Request failed."


def api_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(
            exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        )
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            {
                "error": {
                    "status": 500,
                    "code": "server_error",
                    "message": "An unexpected error occurred.",
                    "fields": {},
                },
                "request_id": get_request_id(),
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    data = response.data
    code = getattr(exc, "default_code", "error")
    if isinstance(exc, exceptions.APIException):
        codes = exc.get_codes()
        if isinstance(codes, str):
            code = codes
    fields = data if isinstance(exc, exceptions.ValidationError) and isinstance(data, dict) else {}
    response.data = {
        "error": {
            "status": response.status_code,
            "code": code,
            "message": _first_message(data),
            "fields": fields,
        },
        "request_id": get_request_id(),
    }
    return response
