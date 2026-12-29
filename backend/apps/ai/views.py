from django.db import transaction
from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .graphs import GRAPH_BUILDERS
from .llm import get_llm
from .models import AIJob, TutorThread
from .serializers import (
    AIJobCreateSerializer,
    AIJobSerializer,
    TutorAskSerializer,
    TutorMessageSerializer,
    TutorThreadDetailSerializer,
    TutorThreadSerializer,
)
from .services import graph_diagrams, tutor_reply
from .tasks import run_ai_job

GRAPH_INFO = {
    "course_designer": "Drafts a complete course outline, reviews it and revises until it passes.",
    "tutor": "Answers learner questions from course materials (RAG) with guardrails.",
    "quiz_generator": "Extracts concepts from a lesson, writes and validates quiz questions.",
    "grading_assistant": "Scores a submission against the rubric and drafts feedback.",
}


class AIStatusView(APIView):
    @extend_schema(tags=["ai"], responses=dict)
    def get(self, request):
        return Response(
            {
                **get_llm().describe(),
                "agents": [
                    {"name": name, "description": GRAPH_INFO[name]} for name in GRAPH_BUILDERS
                ],
            }
        )


class AIGraphsView(APIView):
    @extend_schema(tags=["ai"], responses=dict)
    def get(self, request):
        return Response(graph_diagrams())


class AIJobViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Asynchronous agent runs (course outline, quiz generation, grading assistance).

    ``POST`` enqueues the job on the Celery worker and returns immediately; poll
    ``GET /api/ai/jobs/{id}/`` until ``status`` is ``succeeded`` or ``failed``.
    """

    serializer_class = AIJobSerializer
    filterset_fields = ["kind", "status"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return AIJob.objects.none()
        return AIJob.objects.filter(created_by=self.request.user).select_related("course")

    def get_throttles(self):
        if self.action == "create":
            self.throttle_scope = "ai"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @extend_schema(request=AIJobCreateSerializer, responses={202: AIJobSerializer})
    def create(self, request, *args, **kwargs):
        serializer = AIJobCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        job = AIJob.objects.create(
            kind=serializer.validated_data["kind"],
            input=serializer.validated_data["input"],
            course=serializer.validated_data["course"],
            created_by=request.user,
        )
        transaction.on_commit(lambda: run_ai_job.delay(str(job.pk)))
        job.refresh_from_db()
        return Response(AIJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class TutorThreadViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    filterset_fields = {"course__slug": ["exact"]}
    throttle_scope = "ai"  # used by ScopedRateThrottle on the `messages` action

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return TutorThread.objects.none()
        qs = TutorThread.objects.filter(user=self.request.user).select_related("course")
        if slug := self.request.query_params.get("course"):
            qs = qs.filter(course__slug=slug)
        if self.action == "retrieve":
            return qs.prefetch_related("messages")
        return qs.annotate(message_count=Count("messages")).order_by("-updated_at")

    def get_serializer_class(self):
        return TutorThreadDetailSerializer if self.action == "retrieve" else TutorThreadSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @extend_schema(request=TutorAskSerializer, responses={201: TutorMessageSerializer})
    @action(detail=True, methods=["post"], throttle_classes=[ScopedRateThrottle])
    def messages(self, request, pk=None):
        thread = self.get_object()
        serializer = TutorAskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reply = tutor_reply(thread, serializer.validated_data["content"])
        return Response(TutorMessageSerializer(reply).data, status=status.HTTP_201_CREATED)
