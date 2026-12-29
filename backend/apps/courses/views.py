from django.db.models import Count, Prefetch, Q
from django_filters import rest_framework as filters
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.core.permissions import IsAdminRole

from . import services
from .models import Announcement, Category, Course, Enrollment, Lesson, LessonProgress, Module
from .permissions import IsCourseStaffOrReadOnly
from .selectors import annotate_course_stats, content_access_q, enrolled_q
from .serializers import (
    AnnouncementSerializer,
    ApplyOutlineSerializer,
    CategorySerializer,
    CourseDetailSerializer,
    CourseListSerializer,
    CourseWriteSerializer,
    EnrollmentSerializer,
    LessonSerializer,
    LessonSummarySerializer,
    ModuleSerializer,
)


def _completed_ids(user, course_id) -> set[int]:
    if not user.is_authenticated:
        return set()
    return set(
        LessonProgress.objects.filter(
            enrollment__user=user, enrollment__course_id=course_id
        ).values_list("lesson_id", flat=True)
    )


# --- Categories ------------------------------------------------------------------


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    lookup_field = "slug"
    search_fields = ["name"]
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Category.objects.none()
        return Category.objects.annotate(
            course_count=Count("courses", filter=Q(courses__status=Course.Status.PUBLISHED))
        )

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return super().get_permissions()
        return [IsAdminRole()]

    def perform_create(self, serializer):
        from apps.core.utils import unique_slug

        serializer.save(slug=unique_slug(Category, serializer.validated_data["name"]))


# --- Courses ---------------------------------------------------------------------


class CourseFilter(filters.FilterSet):
    category = filters.CharFilter(field_name="category__slug")
    level = filters.ChoiceFilter(choices=Course.Level.choices)
    status = filters.ChoiceFilter(choices=Course.Status.choices)
    tag = filters.CharFilter(method="filter_tag")
    scope = filters.ChoiceFilter(
        method="filter_scope",
        choices=[("catalog", "Catalog"), ("teaching", "Teaching"), ("enrolled", "Enrolled")],
    )

    class Meta:
        model = Course
        fields = ["category", "level", "status", "tag", "scope"]

    def filter_tag(self, qs, name, value):
        return qs.filter(tags__contains=[value.lower()])

    def filter_scope(self, qs, name, value):
        user = self.request.user
        if value == "teaching":
            return qs.filter(pk__in=Course.objects.managed_by(user).values("pk"))
        if value == "enrolled":
            return qs.filter(enrolled_q(user, course_field=""))
        return qs.filter(status=Course.Status.PUBLISHED)


class CourseViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"
    permission_classes = [IsCourseStaffOrReadOnly]
    learner_actions = ("enroll", "unenroll")
    filterset_class = CourseFilter
    search_fields = ["title", "summary", "description"]
    ordering_fields = ["created_at", "title", "student_count", "published_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Course.objects.none()
        user = self.request.user
        qs = annotate_course_stats(Course.objects.visible_to(user), user)
        if self.action == "retrieve":
            qs = qs.prefetch_related(
                Prefetch(
                    "modules",
                    queryset=Module.objects.prefetch_related(
                        Prefetch("lessons", queryset=Lesson.objects.order_by("order", "id"))
                    ),
                )
            )
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return CourseWriteSerializer
        if self.action == "retrieve":
            return CourseDetailSerializer
        return CourseListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.action == "retrieve" and self.kwargs.get("slug"):
            course_id = (
                Course.objects.filter(slug=self.kwargs["slug"]).values_list("pk", flat=True).first()
            )
            ctx["completed_lesson_ids"] = _completed_ids(self.request.user, course_id)
        return ctx

    def perform_create(self, serializer):
        from apps.core.utils import unique_slug

        title = serializer.validated_data["title"]
        serializer.save(owner=self.request.user, slug=unique_slug(Course, title))

    def create(self, request, *args, **kwargs):
        if not (request.user.is_instructor or request.user.is_admin):
            raise PermissionDenied("Only instructors can create courses.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        course = self.get_queryset().get(pk=serializer.instance.pk)
        data = CourseListSerializer(course, context=self.get_serializer_context()).data
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        user = self.request.user
        if not (user.is_admin or instance.owner_id == user.id):
            raise PermissionDenied("Only the course owner can delete it.")
        if instance.enrollments.filter(status__in=Enrollment.ACTIVE_STATUSES).exists():
            raise ValidationError("This course has enrolled students — archive it instead.")
        instance.delete()

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        services.touch_enrollment(request.user, instance)
        return Response(self.get_serializer(instance).data)

    # -- custom actions ----------------------------------------------------------------

    def _staff_course(self) -> Course:
        course = self.get_object()
        if not course.is_managed_by(self.request.user):
            raise PermissionDenied("Only the course's instructors can do this.")
        return course

    @extend_schema(request=None, responses=EnrollmentSerializer)
    @action(detail=True, methods=["post"])
    def enroll(self, request, slug=None):
        enrollment = services.enroll(request.user, self.get_object())
        return Response(EnrollmentSerializer(enrollment).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=EnrollmentSerializer)
    @action(detail=True, methods=["post"])
    def unenroll(self, request, slug=None):
        enrollment = services.unenroll(request.user, self.get_object())
        return Response(EnrollmentSerializer(enrollment).data)

    @extend_schema(request=None, responses=CourseListSerializer)
    @action(detail=True, methods=["post"])
    def publish(self, request, slug=None):
        services.publish(self._staff_course())
        course = self.get_queryset().get(slug=slug)
        return Response(CourseListSerializer(course, context=self.get_serializer_context()).data)

    @extend_schema(request=None, responses=CourseListSerializer)
    @action(detail=True, methods=["post"])
    def archive(self, request, slug=None):
        services.archive(self._staff_course())
        course = self.get_queryset().get(slug=slug)
        return Response(CourseListSerializer(course, context=self.get_serializer_context()).data)

    @extend_schema(request=ApplyOutlineSerializer, responses=ModuleSerializer(many=True))
    @action(detail=True, methods=["post"], url_path="apply-outline")
    def apply_outline(self, request, slug=None):
        course = self._staff_course()
        serializer = ApplyOutlineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        modules = services.apply_outline(
            course,
            serializer.validated_data["outline"],
            replace=serializer.validated_data["replace"],
        )
        modules = Module.objects.filter(pk__in=[m.pk for m in modules]).prefetch_related("lessons")
        return Response(
            ModuleSerializer(modules, many=True, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        responses=EnrollmentSerializer(many=True),
        parameters=[OpenApiParameter("status", str, description="active|completed|dropped")],
    )
    @action(detail=True, methods=["get"])
    def students(self, request, slug=None):
        course = self._staff_course()
        qs = course.enrollments.select_related("user", "course").order_by("-progress")
        if status_filter := request.query_params.get("status"):
            qs = qs.filter(status=status_filter)
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(EnrollmentSerializer(page, many=True).data)


# --- Modules & lessons ------------------------------------------------------------


class ModuleViewSet(viewsets.ModelViewSet):
    serializer_class = ModuleSerializer
    permission_classes = [IsCourseStaffOrReadOnly]
    filterset_fields = {"course__slug": ["exact"]}
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Module.objects.none()
        user = self.request.user
        visible = Course.objects.visible_to(user).values("pk")
        qs = Module.objects.filter(course__in=visible).select_related("course")
        if slug := self.request.query_params.get("course"):
            qs = qs.filter(course__slug=slug)
        return qs.prefetch_related(Prefetch("lessons", queryset=Lesson.objects.order_by("order")))

    def perform_create(self, serializer):
        course = serializer.validated_data["course"]
        if "order" not in serializer.validated_data:
            serializer.save(order=course.modules.count() + 1)
        else:
            serializer.save()


class LessonViewSet(viewsets.ModelViewSet):
    permission_classes = [IsCourseStaffOrReadOnly]
    learner_actions = ("complete", "uncomplete")
    filterset_fields = {"module": ["exact"], "module__course__slug": ["exact"]}
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Lesson.objects.none()
        user = self.request.user
        visible = Course.objects.visible_to(user).values("pk")
        qs = Lesson.objects.filter(module__course__in=visible).select_related("module__course")
        if slug := self.request.query_params.get("course"):
            qs = qs.filter(module__course__slug=slug)
        return qs.order_by("module__order", "module_id", "order", "id")

    def get_serializer_class(self):
        return LessonSummarySerializer if self.action == "list" else LessonSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        lesson_id = self.kwargs.get("pk")
        course_id = None
        if lesson_id:
            course_id = (
                Lesson.objects.filter(pk=lesson_id)
                .values_list("module__course_id", flat=True)
                .first()
            )
        elif slug := self.request.query_params.get("course"):
            course_id = Course.objects.filter(slug=slug).values_list("pk", flat=True).first()
        if course_id:
            ctx["completed_lesson_ids"] = _completed_ids(user, course_id)
        return ctx

    def retrieve(self, request, *args, **kwargs):
        lesson = self.get_object()
        course = lesson.module.course
        if not (lesson.is_preview or course.can_access_content(request.user)):
            raise PermissionDenied("Enroll in this course to view the lesson.")
        services.touch_enrollment(request.user, course)
        return Response(self.get_serializer(lesson).data)

    def perform_create(self, serializer):
        module = serializer.validated_data["module"]
        if "order" not in serializer.validated_data:
            serializer.save(order=module.lessons.count() + 1)
        else:
            serializer.save()

    @extend_schema(request=None, responses=dict)
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        enrollment = services.complete_lesson(request.user, self.get_object())
        return Response(
            {"completed": True, "progress": enrollment.progress, "status": enrollment.status}
        )

    @extend_schema(request=None, responses=dict)
    @action(detail=True, methods=["post"])
    def uncomplete(self, request, pk=None):
        enrollment = services.uncomplete_lesson(request.user, self.get_object())
        return Response(
            {"completed": False, "progress": enrollment.progress, "status": enrollment.status}
        )


# --- Enrollments ------------------------------------------------------------------


class EnrollmentFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="course__slug")
    status = filters.ChoiceFilter(choices=Enrollment.Status.choices)

    class Meta:
        model = Enrollment
        fields = ["course", "status"]


class EnrollmentViewSet(viewsets.ReadOnlyModelViewSet):
    """Students see their own enrollments; instructors also see their courses' rosters."""

    serializer_class = EnrollmentSerializer
    filterset_class = EnrollmentFilter
    ordering_fields = ["created_at", "progress", "last_accessed_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Enrollment.objects.none()
        user = self.request.user
        qs = Enrollment.objects.select_related("user", "course")
        if user.is_admin:
            return qs
        if self.request.query_params.get("mine") == "true" or user.is_student:
            return qs.filter(user=user)
        managed = Course.objects.managed_by(user).values("pk")
        return qs.filter(Q(user=user) | Q(course__in=managed))


# --- Announcements ----------------------------------------------------------------


class AnnouncementFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="course__slug")

    class Meta:
        model = Announcement
        fields = ["course", "pinned"]


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = [IsCourseStaffOrReadOnly]
    filterset_class = AnnouncementFilter
    search_fields = ["title", "body"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Announcement.objects.none()
        user = self.request.user
        return (
            Announcement.objects.filter(content_access_q(user))
            .select_related("course", "author")
            .order_by("-pinned", "-created_at")
        )

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = services.post_announcement(
            course=data["course"],
            author=self.request.user,
            title=data["title"],
            body=data["body"],
            pinned=data.get("pinned", False),
        )


class MyLearningViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Shortcut: the current user's active courses with progress (dashboard widget)."""

    serializer_class = CourseListSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Course.objects.none()
        user = self.request.user
        qs = Course.objects.filter(enrolled_q(user, course_field=""))
        return annotate_course_stats(qs, user).order_by("-progress")
