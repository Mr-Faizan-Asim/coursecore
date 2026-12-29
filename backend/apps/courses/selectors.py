"""Read-side query helpers (annotations) shared by several views."""

from django.db.models import Count, Exists, IntegerField, OuterRef, Q, QuerySet, Subquery, Sum
from django.db.models.functions import Coalesce

from .models import Course, Enrollment, Lesson, Module


def _aggregate_subquery(qs: QuerySet, ref: str, aggregate) -> Coalesce:
    sub = (
        qs.filter(**{ref: OuterRef("pk")})
        .order_by()
        .values(ref)
        .annotate(value=aggregate)
        .values("value")[:1]
    )
    return Coalesce(Subquery(sub, output_field=IntegerField()), 0)


def annotate_course_stats(qs: QuerySet[Course], user) -> QuerySet[Course]:
    """Add counts and the requesting user's enrollment info without row explosion."""

    qs = (
        qs.select_related("category", "owner")
        .prefetch_related("instructors")
        .annotate(
            lesson_count=_aggregate_subquery(Lesson.objects.all(), "module__course", Count("pk")),
            module_count=_aggregate_subquery(Module.objects.all(), "course", Count("pk")),
            total_minutes=_aggregate_subquery(
                Lesson.objects.all(), "module__course", Sum("duration_minutes")
            ),
            student_count=_aggregate_subquery(
                Enrollment.objects.filter(status__in=Enrollment.ACTIVE_STATUSES),
                "course",
                Count("pk"),
            ),
        )
    )
    if user.is_authenticated:
        mine = Enrollment.objects.filter(course=OuterRef("pk"), user=user).exclude(
            status=Enrollment.Status.DROPPED
        )
        qs = qs.annotate(
            enrollment_status=Subquery(mine.values("status")[:1]),
            progress=Subquery(mine.values("progress")[:1]),
        )
    return qs


def enrolled_q(user, course_field: str = "course") -> Q:
    """Q() matching rows whose course the user is actively enrolled in."""

    return Q(
        Exists(
            Enrollment.objects.filter(
                course=OuterRef(course_field or "pk"),
                user=user,
                status__in=Enrollment.ACTIVE_STATUSES,
            )
        )
    )


def content_access_q(user, course_field: str = "course") -> Q:
    """Q() for objects whose course content the user may read (staff or enrolled)."""

    if user.is_admin:
        return Q()
    managed = Course.objects.managed_by(user).values("pk")
    return Q(**{f"{course_field}__in": managed}) | enrolled_q(user, course_field)
