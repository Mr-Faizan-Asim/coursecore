from django.db.models import Count, Max, Q
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.courses.models import Course
from apps.courses.permissions import IsCourseStaffOrReadOnly
from apps.courses.selectors import content_access_q

from . import services
from .models import Assignment, PublishStatus, Quiz, QuizAttempt, Submission
from .serializers import (
    AssignmentSerializer,
    AttemptInputSerializer,
    GradeSerializer,
    PublicQuizSerializer,
    QuizAttemptSerializer,
    QuizSerializer,
    SubmissionSerializer,
    SubmitSerializer,
)


def _staff_filter(user, course_field: str = "course") -> Q:
    """Rows in courses the user may manage, or published rows in courses they learn in."""

    if user.is_admin:
        return Q()
    managed = Course.objects.managed_by(user).values("pk")
    return Q(**{f"{course_field}__in": managed}) | (
        content_access_q(user, course_field) & Q(status=PublishStatus.PUBLISHED)
    )


# --- Assignments ------------------------------------------------------------------


class AssignmentFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="course__slug")
    status = filters.ChoiceFilter(choices=PublishStatus.choices)
    upcoming = filters.BooleanFilter(method="filter_upcoming")

    class Meta:
        model = Assignment
        fields = ["course", "status", "upcoming"]

    def filter_upcoming(self, qs, name, value):
        from django.utils import timezone

        if value:
            return qs.filter(due_at__gte=timezone.now())
        return qs


class AssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssignmentSerializer
    permission_classes = [IsCourseStaffOrReadOnly]
    learner_actions = ("submit",)
    filterset_class = AssignmentFilter
    search_fields = ["title", "description"]
    ordering_fields = ["due_at", "created_at", "title"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Assignment.objects.none()
        user = self.request.user
        return (
            Assignment.objects.filter(_staff_filter(user))
            .select_related("course")
            .annotate(
                submission_count=Count("submissions", distinct=True),
                graded_count=Count(
                    "submissions",
                    filter=Q(submissions__status=Submission.Status.GRADED),
                    distinct=True,
                ),
            )
            .order_by("due_at", "id")
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        if user.is_authenticated:
            ctx["my_submissions"] = {
                s.assignment_id: s for s in Submission.objects.filter(student=user)
            }
        return ctx

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @extend_schema(request=SubmitSerializer, responses=SubmissionSerializer)
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        serializer = SubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submission = services.submit_assignment(
            assignment=self.get_object(), student=request.user, **serializer.validated_data
        )
        return Response(SubmissionSerializer(submission).data, status=status.HTTP_201_CREATED)


class SubmissionFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="assignment__course__slug")
    status = filters.ChoiceFilter(choices=Submission.Status.choices)

    class Meta:
        model = Submission
        fields = ["assignment", "course", "status"]


class SubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SubmissionSerializer
    filterset_class = SubmissionFilter
    ordering_fields = ["submitted_at", "graded_at", "score"]
    ordering = ["-submitted_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Submission.objects.none()
        user = self.request.user
        qs = Submission.objects.select_related("assignment__course", "student", "graded_by")
        if user.is_admin:
            return qs
        managed = Course.objects.managed_by(user).values("pk")
        return qs.filter(Q(student=user) | Q(assignment__course__in=managed))

    @extend_schema(request=GradeSerializer, responses=SubmissionSerializer)
    @action(detail=True, methods=["post"])
    def grade(self, request, pk=None):
        submission = self.get_object()
        serializer = GradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submission = services.grade_submission(
            submission=submission, grader=request.user, **serializer.validated_data
        )
        return Response(SubmissionSerializer(submission).data)


# --- Quizzes ------------------------------------------------------------------------


class QuizFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="course__slug")
    status = filters.ChoiceFilter(choices=PublishStatus.choices)

    class Meta:
        model = Quiz
        fields = ["course", "lesson", "status"]


class QuizViewSet(viewsets.ModelViewSet):
    permission_classes = [IsCourseStaffOrReadOnly]
    learner_actions = ("attempt",)
    filterset_class = QuizFilter
    search_fields = ["title", "description"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Quiz.objects.none()
        user = self.request.user
        qs = (
            Quiz.objects.filter(_staff_filter(user))
            .select_related("course")
            .prefetch_related("questions")
            .annotate(
                question_count=Count("questions", distinct=True),
                best_score=Max("attempts__score", filter=Q(attempts__student=user)),
            )
        )
        return qs.order_by("-created_at")

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return QuizSerializer
        if self.action == "retrieve" and self.kwargs.get("pk"):
            quiz = Quiz.objects.filter(pk=self.kwargs["pk"]).select_related("course").first()
            if quiz and quiz.course.is_managed_by(self.request.user):
                return QuizSerializer
        return PublicQuizSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @extend_schema(request=AttemptInputSerializer, responses=dict)
    @action(detail=True, methods=["post"])
    def attempt(self, request, pk=None):
        serializer = AttemptInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attempt, review = services.attempt_quiz(
            quiz=self.get_object(),
            student=request.user,
            answers=serializer.validated_data["answers"],
        )
        return Response(
            {"attempt": QuizAttemptSerializer(attempt).data, "review": review},
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(responses=QuizAttemptSerializer(many=True))
    @action(detail=True, methods=["get"])
    def attempts(self, request, pk=None):
        quiz = self.get_object()
        qs = QuizAttempt.objects.filter(quiz=quiz).select_related("student", "quiz")
        own_only = request.query_params.get("mine") == "true"
        if own_only or not quiz.course.is_managed_by(request.user):
            qs = qs.filter(student=request.user)
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(QuizAttemptSerializer(page, many=True).data)

    def perform_destroy(self, instance):
        if not instance.course.is_managed_by(self.request.user):
            raise PermissionDenied()
        instance.delete()
