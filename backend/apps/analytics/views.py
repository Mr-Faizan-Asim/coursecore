"""Role-aware dashboard analytics computed with database aggregations."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai.models import AIJob
from apps.assessments.models import Assignment, PublishStatus, QuizAttempt, Submission
from apps.courses.models import Course, Enrollment, Lesson, LessonProgress

User = get_user_model()


def _daily_series(qs, field: str, days: int) -> list[dict]:
    start = timezone.now().date() - timedelta(days=days - 1)
    rows = (
        qs.filter(**{f"{field}__date__gte": start})
        .order_by()
        .annotate(day=TruncDate(field))
        .values("day")
        .annotate(value=Count("pk"))
    )
    counts = {r["day"]: r["value"] for r in rows}
    return [
        {
            "date": (start + timedelta(days=i)).isoformat(),
            "value": counts.get(start + timedelta(days=i), 0),
        }
        for i in range(days)
    ]


def _card(key: str, label: str, value, hint: str = "") -> dict:
    return {"key": key, "label": label, "value": value, "hint": hint}


def _upcoming_for_student(user, limit: int = 6) -> list[dict]:
    now = timezone.now()
    submitted = set(Submission.objects.filter(student=user).values_list("assignment_id", flat=True))
    qs = (
        Assignment.objects.filter(
            status=PublishStatus.PUBLISHED,
            due_at__gte=now - timedelta(days=1),
            course__enrollments__user=user,
            course__enrollments__status=Enrollment.Status.ACTIVE,
        )
        .select_related("course")
        .order_by("due_at")[:limit]
    )
    return [
        {
            "id": a.pk,
            "title": a.title,
            "course": a.course.slug,
            "course_title": a.course.title,
            "due_at": a.due_at,
            "submitted": a.pk in submitted,
        }
        for a in qs
    ]


class OverviewView(APIView):
    @extend_schema(tags=["analytics"], responses=dict)
    def get(self, request):
        user = request.user
        if user.is_admin:
            return Response(self._admin())
        if user.is_instructor:
            return Response(self._instructor(user))
        return Response(self._student(user))

    # -- student -----------------------------------------------------------------------

    def _student(self, user) -> dict:
        enrollments = Enrollment.objects.filter(user=user).exclude(status=Enrollment.Status.DROPPED)
        agg = enrollments.aggregate(
            total=Count("pk"),
            completed=Count("pk", filter=Q(status=Enrollment.Status.COMPLETED)),
            avg=Avg("progress"),
        )
        graded = Submission.objects.filter(student=user, status=Submission.Status.GRADED)
        recent_grades = [
            {
                "id": s.pk,
                "assignment": s.assignment.title,
                "course_title": s.assignment.course.title,
                "score": float(s.score or 0),
                "max_points": s.assignment.max_points,
                "graded_at": s.graded_at,
            }
            for s in graded.select_related("assignment__course").order_by("-graded_at")[:5]
        ]
        quiz_avg = QuizAttempt.objects.filter(student=user).aggregate(a=Avg("score"))["a"]
        return {
            "role": "student",
            "cards": [
                _card("enrolled", "Courses in progress", agg["total"] - agg["completed"]),
                _card("completed", "Courses completed", agg["completed"]),
                _card("progress", "Average progress", round(agg["avg"] or 0, 1), "%"),
                _card("quiz", "Quiz average", round(quiz_avg or 0, 1), "%"),
            ],
            "upcoming": _upcoming_for_student(user),
            "recent_grades": recent_grades,
            "activity": _daily_series(
                LessonProgress.objects.filter(enrollment__user=user), "completed_at", 14
            ),
        }

    # -- instructor -----------------------------------------------------------------

    def _instructor(self, user) -> dict:
        courses = Course.objects.managed_by(user)
        enrollments = Enrollment.objects.filter(
            course__in=courses, status__in=Enrollment.ACTIVE_STATUSES
        )
        pending = Submission.objects.filter(
            assignment__course__in=courses, status=Submission.Status.SUBMITTED
        )
        per_course = list(
            courses.annotate(
                students=Count(
                    "enrollments",
                    filter=Q(enrollments__status__in=Enrollment.ACTIVE_STATUSES),
                    distinct=True,
                ),
                avg_progress=Avg(
                    "enrollments__progress",
                    filter=Q(enrollments__status__in=Enrollment.ACTIVE_STATUSES),
                ),
                completed=Count(
                    "enrollments",
                    filter=Q(enrollments__status=Enrollment.Status.COMPLETED),
                    distinct=True,
                ),
            )
            .values("slug", "title", "status", "students", "avg_progress", "completed")
            .order_by("-students")
        )
        for row in per_course:
            row["avg_progress"] = round(row["avg_progress"] or 0, 1)
        to_grade = [
            {
                "id": s.pk,
                "assignment": s.assignment.title,
                "course_title": s.assignment.course.title,
                "student": s.student.full_name or s.student.email,
                "submitted_at": s.submitted_at,
            }
            for s in pending.select_related("assignment__course", "student").order_by(
                "submitted_at"
            )[:6]
        ]
        avg_progress = enrollments.aggregate(a=Avg("progress"))["a"]
        return {
            "role": "instructor",
            "cards": [
                _card("courses", "Courses teaching", courses.count()),
                _card("students", "Active learners", enrollments.values("user").distinct().count()),
                _card("pending", "Awaiting grading", pending.count()),
                _card("progress", "Avg. learner progress", round(avg_progress or 0, 1), "%"),
            ],
            "courses": per_course,
            "to_grade": to_grade,
            "activity": _daily_series(
                Enrollment.objects.filter(course__in=courses), "created_at", 30
            ),
        }

    # -- admin -------------------------------------------------------------------------

    def _admin(self) -> dict:
        roles = User.objects.aggregate(
            total=Count("pk"),
            admins=Count("pk", filter=Q(role=User.Role.ADMIN)),
            instructors=Count("pk", filter=Q(role=User.Role.INSTRUCTOR)),
            students=Count("pk", filter=Q(role=User.Role.STUDENT)),
        )
        course_status = dict(
            Course.objects.order_by()
            .values_list("status")
            .annotate(c=Count("pk"))
            .values_list("status", "c")
        )
        top = list(
            Course.objects.annotate(
                students=Count(
                    "enrollments",
                    filter=Q(enrollments__status__in=Enrollment.ACTIVE_STATUSES),
                )
            )
            .values("slug", "title", "students")
            .order_by("-students")[:5]
        )
        ai_jobs = AIJob.objects.aggregate(
            total=Count("pk"), failed=Count("pk", filter=Q(status=AIJob.Status.FAILED))
        )
        return {
            "role": "admin",
            "cards": [
                _card("users", "Users", roles["total"]),
                _card("published", "Published courses", course_status.get("published", 0)),
                _card(
                    "enrollments",
                    "Active enrollments",
                    Enrollment.objects.filter(status__in=Enrollment.ACTIVE_STATUSES).count(),
                ),
                _card("ai_jobs", "AI jobs run", ai_jobs["total"], f"{ai_jobs['failed']} failed"),
            ],
            "users_by_role": [
                {"role": "Students", "value": roles["students"]},
                {"role": "Instructors", "value": roles["instructors"]},
                {"role": "Admins", "value": roles["admins"]},
            ],
            "courses_by_status": [
                {"status": s.label, "value": course_status.get(s.value, 0)} for s in Course.Status
            ],
            "top_courses": top,
            "activity": _daily_series(Enrollment.objects.all(), "created_at", 30),
        }


class CourseAnalyticsView(APIView):
    @extend_schema(tags=["analytics"], responses=dict)
    def get(self, request, slug: str):
        course = get_object_or_404(Course, slug=slug)
        if not course.is_managed_by(request.user):
            raise PermissionDenied("Only course staff can view course analytics.")

        enrollments = course.enrollments.filter(status__in=Enrollment.ACTIVE_STATUSES)
        total_students = enrollments.count()
        buckets = [(0, 25), (25, 50), (50, 75), (75, 100)]
        distribution = [
            {
                "bucket": f"{lo}-{hi}%",
                "value": enrollments.filter(progress__gte=lo, progress__lt=hi).count(),
            }
            for lo, hi in buckets
        ]
        distribution.append(
            {"bucket": "Done", "value": enrollments.filter(progress__gte=100).count()}
        )

        lessons = (
            Lesson.objects.filter(module__course=course)
            .annotate(
                done=Count(
                    "progress_records",
                    filter=Q(progress_records__enrollment__status__in=Enrollment.ACTIVE_STATUSES),
                )
            )
            .order_by("module__order", "order")
            .values("id", "title", "done")
        )
        lesson_completion = [
            {
                "lesson": row["title"],
                "rate": round(row["done"] * 100 / total_students, 1) if total_students else 0,
            }
            for row in lessons
        ]

        assignments = [
            {
                "id": a.pk,
                "title": a.title,
                "submissions": a.subs,
                "avg_score": round(float(a.avg_score), 1) if a.avg_score is not None else None,
                "max_points": a.max_points,
            }
            for a in course.assignments.annotate(
                subs=Count("submissions"), avg_score=Avg("submissions__score")
            )
        ]
        quizzes = [
            {
                "id": q.pk,
                "title": q.title,
                "attempts": q.n,
                "avg_score": round(q.avg or 0, 1),
                "pass_rate": round(q.passed * 100 / q.n, 1) if q.n else 0,
            }
            for q in course.quizzes.annotate(
                n=Count("attempts"),
                avg=Avg("attempts__score"),
                passed=Count("attempts", filter=Q(attempts__passed=True)),
            )
        ]
        return Response(
            {
                "course": {"slug": course.slug, "title": course.title},
                "students": total_students,
                "avg_progress": round(enrollments.aggregate(a=Avg("progress"))["a"] or 0, 1),
                "progress_distribution": distribution,
                "lesson_completion": lesson_completion,
                "assignments": assignments,
                "quizzes": quizzes,
                "enrollment_trend": _daily_series(course.enrollments.all(), "created_at", 30),
                "generated_at": date.today().isoformat(),
            }
        )
