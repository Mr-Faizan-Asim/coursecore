"""Background jobs that fan out notifications (run on the Celery worker)."""

import logging
from datetime import timedelta

from celery import shared_task
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Notification
from .services import notify

logger = logging.getLogger(__name__)


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def fan_out_announcement(announcement_id: int) -> int:
    from apps.courses.models import Announcement, Enrollment

    announcement = Announcement.objects.select_related("course").filter(pk=announcement_id).first()
    if announcement is None:
        return 0
    course = announcement.course
    students = get_user_model().objects.filter(
        enrollments__course=course, enrollments__status__in=Enrollment.ACTIVE_STATUSES
    )
    created = notify(
        students,
        kind=Notification.Kind.ANNOUNCEMENT,
        title=f"{course.title}: {announcement.title}",
        body=announcement.body[:500],
        url=f"/courses/{course.slug}?tab=announcements",
        dedupe_key=f"announcement:{announcement.pk}",
    )
    logger.info("Announcement %s fanned out to %s students", announcement.pk, created)
    return created


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def notify_new_submission(submission_id: int) -> int:
    from apps.assessments.models import Submission

    submission = (
        Submission.objects.select_related("assignment__course__owner", "student")
        .filter(pk=submission_id)
        .first()
    )
    if submission is None:
        return 0
    course = submission.assignment.course
    staff = [course.owner, *course.instructors.all()]
    return notify(
        staff,
        kind=Notification.Kind.SUBMISSION,
        title=f"New submission: {submission.assignment.title}",
        body=f"{submission.student} submitted work for {course.title}.",
        url=f"/grading?submission={submission.pk}",
    )


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def notify_submission_graded(submission_id: int) -> int:
    from apps.assessments.models import Submission

    submission = (
        Submission.objects.select_related("assignment__course", "student")
        .filter(pk=submission_id)
        .first()
    )
    if submission is None:
        return 0
    assignment = submission.assignment
    return notify(
        [submission.student],
        kind=Notification.Kind.GRADED,
        title=f"Graded: {assignment.title}",
        body=f"You scored {submission.score}/{assignment.max_points}.",
        url=f"/courses/{assignment.course.slug}?tab=assignments",
    )


@shared_task
def send_due_reminders(hours: int = 24) -> int:
    """Remind enrolled students about published assignments due within ``hours``."""

    from apps.assessments.models import Assignment, PublishStatus
    from apps.courses.models import Enrollment

    now = timezone.now()
    due = Assignment.objects.filter(
        status=PublishStatus.PUBLISHED, due_at__gt=now, due_at__lte=now + timedelta(hours=hours)
    ).select_related("course")
    total = 0
    User = get_user_model()
    for assignment in due:
        pending = User.objects.filter(
            enrollments__course=assignment.course,
            enrollments__status=Enrollment.Status.ACTIVE,
        ).exclude(submissions__assignment=assignment)
        total += notify(
            pending,
            kind=Notification.Kind.DUE_SOON,
            title=f"Due soon: {assignment.title}",
            body=f"{assignment.course.title} — due {assignment.due_at:%a %d %b, %H:%M} UTC.",
            url=f"/courses/{assignment.course.slug}?tab=assignments",
            dedupe_key=f"due:{assignment.pk}",
        )
    logger.info("Due-date reminders sent: %s", total)
    return total
