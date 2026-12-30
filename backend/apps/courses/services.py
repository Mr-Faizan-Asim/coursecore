"""Course domain services.

Business rules live here rather than in views or serializers so they can be
reused by the API, Celery tasks, AI agents and management commands alike.
"""

from __future__ import annotations

import logging

from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Announcement, Course, Enrollment, Lesson, LessonProgress, Module

logger = logging.getLogger(__name__)


# --- Enrollment -------------------------------------------------------------------


@transaction.atomic
def enroll(user, course: Course) -> Enrollment:
    if course.status != Course.Status.PUBLISHED:
        raise ValidationError("This course is not open for enrollment.")
    if course.is_managed_by(user):
        raise ValidationError("Instructors cannot enroll in a course they teach.")

    # Lock the course row so concurrent enrollments cannot exceed capacity.
    course = Course.objects.select_for_update().get(pk=course.pk)
    enrollment = Enrollment.objects.filter(user=user, course=course).first()
    if enrollment and enrollment.status in Enrollment.ACTIVE_STATUSES:
        return enrollment

    if course.capacity is not None:
        taken = course.enrollments.filter(status__in=Enrollment.ACTIVE_STATUSES).count()
        if taken >= course.capacity:
            raise ValidationError("This course is full.")

    if enrollment:
        enrollment.status = Enrollment.Status.ACTIVE
        enrollment.save(update_fields=["status", "updated_at"])
        recompute_progress(enrollment)
    else:
        enrollment = Enrollment.objects.create(user=user, course=course)
    logger.info("User %s enrolled in course %s", user.pk, course.pk)
    return enrollment


def unenroll(user, course: Course) -> Enrollment:
    enrollment = Enrollment.objects.filter(user=user, course=course).first()
    if not enrollment or enrollment.status == Enrollment.Status.DROPPED:
        raise ValidationError("You are not enrolled in this course.")
    enrollment.status = Enrollment.Status.DROPPED
    enrollment.save(update_fields=["status", "updated_at"])
    logger.info("User %s dropped course %s", user.pk, course.pk)
    return enrollment


# --- Progress ---------------------------------------------------------------------


def _require_enrollment(user, lesson: Lesson) -> Enrollment:
    enrollment = lesson.module.course.active_enrollment_for(user)
    if enrollment is None:
        raise PermissionDenied("Enroll in the course to track progress.")
    return enrollment


def recompute_progress(enrollment: Enrollment) -> Enrollment:
    from apps.certificates.services import issue_certificate

    total = Lesson.objects.filter(module__course_id=enrollment.course_id).count()
    done = enrollment.lesson_progress.filter(lesson__module__course_id=enrollment.course_id).count()
    progress = round(done * 100 / total, 1) if total else 0.0
    enrollment.progress = min(progress, 100.0)

    finished = total > 0 and done >= total and enrollment.status == Enrollment.Status.ACTIVE
    if finished:
        enrollment.status = Enrollment.Status.COMPLETED
        enrollment.completed_at = timezone.now()
    elif done < total and enrollment.status == Enrollment.Status.COMPLETED:
        enrollment.status = Enrollment.Status.ACTIVE
        enrollment.completed_at = None
    enrollment.save(update_fields=["progress", "status", "completed_at", "updated_at"])
    if finished:
        issue_certificate(enrollment)
    return enrollment


@transaction.atomic
def complete_lesson(user, lesson: Lesson) -> Enrollment:
    enrollment = _require_enrollment(user, lesson)
    LessonProgress.objects.get_or_create(enrollment=enrollment, lesson=lesson)
    enrollment.last_accessed_at = timezone.now()
    return recompute_progress(enrollment)


@transaction.atomic
def uncomplete_lesson(user, lesson: Lesson) -> Enrollment:
    enrollment = _require_enrollment(user, lesson)
    LessonProgress.objects.filter(enrollment=enrollment, lesson=lesson).delete()
    return recompute_progress(enrollment)


def touch_enrollment(user, course: Course) -> None:
    Enrollment.objects.filter(
        user=user, course=course, status__in=Enrollment.ACTIVE_STATUSES
    ).update(last_accessed_at=timezone.now())


# --- Publishing -------------------------------------------------------------------


def publish(course: Course) -> Course:
    if not Lesson.objects.filter(module__course=course).exists():
        raise ValidationError("Add at least one lesson before publishing.")
    course.mark_published()
    course.save(update_fields=["status", "published_at", "updated_at"])
    return course


def archive(course: Course) -> Course:
    course.status = Course.Status.ARCHIVED
    course.save(update_fields=["status", "updated_at"])
    return course


# --- Outline (AI) -----------------------------------------------------------------


@transaction.atomic
def apply_outline(course: Course, outline: dict, *, replace: bool = False) -> list[Module]:
    """Materialise an AI-generated outline as modules + lessons.

    ``outline`` follows :class:`apps.ai.schemas.CourseOutline` (``modules`` →
    ``lessons``). By default modules are appended after existing ones.
    """

    modules_data = outline.get("modules") or []
    if not modules_data:
        raise ValidationError("The outline has no modules.")

    if replace:
        course.modules.all().delete()
    start = (course.modules.aggregate(m=Max("order"))["m"] or 0) + 1 if not replace else 1

    created: list[Module] = []
    for m_index, module_data in enumerate(modules_data):
        module = Module.objects.create(
            course=course,
            title=str(module_data.get("title", f"Module {m_index + 1}"))[:160],
            summary=str(module_data.get("summary", "")),
            order=start + m_index,
        )
        for l_index, lesson_data in enumerate(module_data.get("lessons") or []):
            Lesson.objects.create(
                module=module,
                title=str(lesson_data.get("title", f"Lesson {l_index + 1}"))[:160],
                content=str(lesson_data.get("content") or lesson_data.get("summary", "")),
                duration_minutes=max(1, int(lesson_data.get("duration_minutes") or 10)),
                order=l_index + 1,
            )
        created.append(module)

    if outline.get("description") and not course.description:
        course.description = outline["description"]
        course.save(update_fields=["description", "updated_at"])
    return created


# --- Announcements ----------------------------------------------------------------


def post_announcement(*, course: Course, author, title: str, body: str, pinned: bool = False):
    from apps.notifications.tasks import fan_out_announcement

    announcement = Announcement.objects.create(
        course=course, author=author, title=title, body=body, pinned=pinned
    )
    transaction.on_commit(lambda: fan_out_announcement.delay(announcement.pk))
    return announcement
