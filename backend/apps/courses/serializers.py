import re

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import User
from apps.accounts.serializers import UserSummarySerializer

from .models import Announcement, Category, Course, Enrollment, Lesson, Module

HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


class CategorySerializer(serializers.ModelSerializer):
    course_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "course_count"]
        read_only_fields = ["id", "slug", "course_count"]


class CategoryRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]
        read_only_fields = fields


# --- Lessons & modules -----------------------------------------------------------


class LessonSummarySerializer(serializers.ModelSerializer):
    completed = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = [
            "id",
            "module",
            "title",
            "kind",
            "duration_minutes",
            "order",
            "is_preview",
            "completed",
        ]
        read_only_fields = fields

    def get_completed(self, obj) -> bool:
        return obj.pk in self.context.get("completed_lesson_ids", set())


class LessonSerializer(serializers.ModelSerializer):
    course = serializers.SlugRelatedField(source="module.course", slug_field="slug", read_only=True)
    course_title = serializers.CharField(source="module.course.title", read_only=True)
    module_title = serializers.CharField(source="module.title", read_only=True)
    completed = serializers.SerializerMethodField()
    previous_lesson = serializers.SerializerMethodField()
    next_lesson = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = [
            "id",
            "module",
            "module_title",
            "course",
            "course_title",
            "title",
            "kind",
            "content",
            "video_url",
            "duration_minutes",
            "order",
            "is_preview",
            "completed",
            "previous_lesson",
            "next_lesson",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_module(self, module):
        request = self.context["request"]
        if not module.course.is_managed_by(request.user):
            raise PermissionDenied("You cannot add lessons to this course.")
        return module

    def get_completed(self, obj) -> bool:
        return obj.pk in self.context.get("completed_lesson_ids", set())

    def _ordered_ids(self, obj) -> list[int]:
        cache = self.context.setdefault("_ordered_lessons", {})
        course_id = obj.module.course_id
        if course_id not in cache:
            cache[course_id] = list(
                Lesson.objects.filter(module__course_id=course_id)
                .order_by("module__order", "module_id", "order", "id")
                .values_list("id", flat=True)
            )
        return cache[course_id]

    def get_previous_lesson(self, obj) -> int | None:
        ids = self._ordered_ids(obj)
        idx = ids.index(obj.pk) if obj.pk in ids else -1
        return ids[idx - 1] if idx > 0 else None

    def get_next_lesson(self, obj) -> int | None:
        ids = self._ordered_ids(obj)
        idx = ids.index(obj.pk) if obj.pk in ids else -1
        return ids[idx + 1] if 0 <= idx < len(ids) - 1 else None


class ModuleSerializer(serializers.ModelSerializer):
    lessons = LessonSummarySerializer(many=True, read_only=True)
    course = serializers.SlugRelatedField(slug_field="slug", queryset=Course.objects.all())

    class Meta:
        model = Module
        fields = ["id", "course", "title", "summary", "order", "lessons"]
        read_only_fields = ["id", "lessons"]

    def validate_course(self, course):
        request = self.context["request"]
        if not course.is_managed_by(request.user):
            raise PermissionDenied("You cannot add modules to this course.")
        return course


# --- Courses -------------------------------------------------------------------------


class CourseListSerializer(serializers.ModelSerializer):
    category = CategoryRefSerializer(read_only=True)
    owner = UserSummarySerializer(read_only=True)
    lesson_count = serializers.IntegerField(read_only=True, default=0)
    module_count = serializers.IntegerField(read_only=True, default=0)
    student_count = serializers.IntegerField(read_only=True, default=0)
    total_minutes = serializers.IntegerField(read_only=True, default=0)
    enrollment_status = serializers.CharField(read_only=True, default=None)
    progress = serializers.FloatField(read_only=True, default=None)
    can_manage = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "summary",
            "category",
            "level",
            "status",
            "owner",
            "cover_color",
            "tags",
            "capacity",
            "start_date",
            "end_date",
            "published_at",
            "created_at",
            "lesson_count",
            "module_count",
            "student_count",
            "total_minutes",
            "enrollment_status",
            "progress",
            "can_manage",
        ]
        read_only_fields = fields

    def get_can_manage(self, obj) -> bool:
        user = self.context["request"].user
        if not user.is_authenticated:
            return False
        if user.is_admin or obj.owner_id == user.id:
            return True
        return any(i.pk == user.pk for i in obj.instructors.all())


class CourseDetailSerializer(CourseListSerializer):
    instructors = UserSummarySerializer(many=True, read_only=True)
    modules = serializers.SerializerMethodField()

    class Meta(CourseListSerializer.Meta):
        fields = [*CourseListSerializer.Meta.fields, "description", "instructors", "modules"]
        read_only_fields = fields

    @extend_schema_field(ModuleSerializer(many=True))
    def get_modules(self, obj):
        modules = obj.modules.all()  # prefetched with lessons
        return ModuleSerializer(modules, many=True, context=self.context).data


class CourseWriteSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        slug_field="slug", queryset=Category.objects.all(), allow_null=True, required=False
    )
    instructor_ids = serializers.PrimaryKeyRelatedField(
        source="instructors",
        many=True,
        required=False,
        queryset=User.objects.filter(role=User.Role.INSTRUCTOR, is_active=True),
    )
    tags = serializers.ListField(
        child=serializers.CharField(max_length=30), max_length=12, required=False
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "summary",
            "description",
            "category",
            "level",
            "capacity",
            "start_date",
            "end_date",
            "cover_color",
            "tags",
            "instructor_ids",
        ]
        read_only_fields = ["id", "slug"]

    def validate_cover_color(self, value: str) -> str:
        if not HEX_COLOR.match(value):
            raise serializers.ValidationError("Use a hex colour such as #4f46e5.")
        return value.lower()

    def validate_tags(self, value: list[str]) -> list[str]:
        seen: list[str] = []
        for tag in value:
            clean = tag.strip().lower()
            if clean and clean not in seen:
                seen.append(clean)
        return seen

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date must be after start date."})
        return attrs


class ApplyOutlineSerializer(serializers.Serializer):
    outline = serializers.DictField()
    replace = serializers.BooleanField(default=False)


# --- Enrollments ------------------------------------------------------------------


class CourseRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ["id", "slug", "title", "cover_color", "level", "status"]
        read_only_fields = fields


class EnrollmentSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    course = CourseRefSerializer(read_only=True)
    enrolled_at = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "user",
            "course",
            "status",
            "progress",
            "enrolled_at",
            "completed_at",
            "last_accessed_at",
        ]
        read_only_fields = fields


# --- Announcements ----------------------------------------------------------------


class AnnouncementSerializer(serializers.ModelSerializer):
    author = UserSummarySerializer(read_only=True)
    course = serializers.SlugRelatedField(slug_field="slug", queryset=Course.objects.all())
    course_title = serializers.CharField(source="course.title", read_only=True)

    class Meta:
        model = Announcement
        fields = [
            "id",
            "course",
            "course_title",
            "author",
            "title",
            "body",
            "pinned",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "author", "created_at", "updated_at"]

    def validate_course(self, course):
        if not course.is_managed_by(self.context["request"].user):
            raise PermissionDenied("Only course staff can post announcements.")
        return course
