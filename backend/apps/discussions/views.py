from django.db.models import Count, Exists, OuterRef
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.courses.selectors import content_access_q

from . import services
from .models import Discussion, Reply
from .serializers import DiscussionDetailSerializer, DiscussionSerializer, ReplySerializer


def _check_can_delete(user, obj, course) -> None:
    if obj.author_id != user.pk and not course.is_managed_by(user):
        raise PermissionDenied("Only the author or course staff can delete this.")


class DiscussionFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="course__slug")
    answered = filters.BooleanFilter(field_name="is_answered")

    class Meta:
        model = Discussion
        fields = ["course", "lesson", "answered"]


class DiscussionViewSet(viewsets.ModelViewSet):
    """Course discussions, open to enrolled learners and course staff."""

    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_class = DiscussionFilter
    search_fields = ["title", "body"]
    ordering_fields = ["created_at", "last_activity_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Discussion.objects.none()
        qs = (
            Discussion.objects.filter(content_access_q(self.request.user))
            .select_related("course", "lesson", "author")
            .annotate(
                reply_count=Count("replies"),
                is_answered=Exists(Reply.objects.filter(discussion=OuterRef("pk"), is_answer=True)),
            )
            .order_by("-pinned", "-last_activity_at")
        )
        return qs.prefetch_related("replies__author") if self.action == "retrieve" else qs

    def get_serializer_class(self):
        return DiscussionDetailSerializer if self.action == "retrieve" else DiscussionSerializer

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = services.start_discussion(
            author=self.request.user,
            course=data["course"],
            lesson=data.get("lesson"),
            title=data["title"],
            body=data["body"],
        )

    def perform_destroy(self, instance):
        _check_can_delete(self.request.user, instance, instance.course)
        instance.delete()

    @extend_schema(request=ReplySerializer, responses={201: ReplySerializer})
    @action(detail=True, methods=["post"], serializer_class=ReplySerializer)
    def replies(self, request, pk=None):
        discussion = self.get_object()
        serializer = ReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reply = services.add_reply(
            author=request.user, discussion=discussion, body=serializer.validated_data["body"]
        )
        return Response(ReplySerializer(reply).data, status=status.HTTP_201_CREATED)


class ReplyViewSet(
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    http_method_names = ["patch", "post", "delete", "head", "options"]
    serializer_class = ReplySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Reply.objects.none()
        return Reply.objects.filter(
            content_access_q(self.request.user, "discussion__course")
        ).select_related("discussion__course", "author")

    def perform_update(self, serializer):
        if serializer.instance.author_id != self.request.user.pk:
            raise PermissionDenied("Only the author can edit this reply.")
        serializer.save()

    def perform_destroy(self, instance):
        _check_can_delete(self.request.user, instance, instance.discussion.course)
        instance.delete()

    @extend_schema(request=None, responses=ReplySerializer)
    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        reply = services.set_answer(user=request.user, reply=self.get_object(), accepted=True)
        return Response(ReplySerializer(reply).data)

    @extend_schema(request=None, responses=ReplySerializer)
    @action(detail=True, methods=["post"])
    def unaccept(self, request, pk=None):
        reply = services.set_answer(user=request.user, reply=self.get_object(), accepted=False)
        return Response(ReplySerializer(reply).data)
