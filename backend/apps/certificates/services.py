"""Certificate rules: when one is issued and who may revoke it."""

from __future__ import annotations

import logging

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.courses.models import Enrollment
from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Certificate

logger = logging.getLogger(__name__)


def _public_name(user, fallback: str) -> str:
    """Certificates are public, so never fall back to an email address."""

    return f"{user.first_name} {user.last_name}".strip() or fallback


@transaction.atomic
def issue_certificate(enrollment: Enrollment) -> Certificate | None:
    """Issue the certificate for a completed enrollment (idempotent).

    A learner gets one certificate per course. A revoked certificate is returned
    as it is: finishing the course again does not bring it back.
    """

    if enrollment.status != Enrollment.Status.COMPLETED:
        return None

    course = enrollment.course
    totals = course.lessons().aggregate(count=Count("pk"), minutes=Sum("duration_minutes"))
    certificate, created = Certificate.objects.get_or_create(
        user=enrollment.user,
        course=course,
        defaults={
            "learner_name": _public_name(enrollment.user, "CourseCore learner"),
            "course_title": course.title,
            "instructor_name": _public_name(course.owner, ""),
            "lesson_count": totals["count"],
            "total_minutes": totals["minutes"] or 0,
            "issued_at": enrollment.completed_at or timezone.now(),
        },
    )
    if created:
        notify(
            [enrollment.user],
            kind=Notification.Kind.CERTIFICATE,
            title=f"Certificate ready: {course.title}",
            body="You completed every lesson. Your certificate is ready to share.",
            url=f"/certificates/{certificate.code}",
            dedupe_key=f"certificate:{certificate.pk}",
        )
        logger.info("Certificate %s issued to user %s", certificate.pk, enrollment.user_id)
    return certificate


def revoke_certificate(certificate: Certificate, *, reason: str) -> Certificate:
    if not certificate.is_valid:
        raise ValidationError("This certificate is already revoked.")
    certificate.revoked_at = timezone.now()
    certificate.revoked_reason = reason
    certificate.save(update_fields=["revoked_at", "revoked_reason", "updated_at"])
    logger.info("Certificate %s revoked", certificate.pk)
    return certificate
