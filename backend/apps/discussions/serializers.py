from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import User
from apps.courses.models import Course, Lesson

from .models import Discussion, Reply


class DiscussionAuthorSerializer(serializers.ModelSerializer):
    """Classmates see a name and role, never an email address."""

    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "full_name", "role"]
        read_only_fields = fields

    def get_full_name(self, user) -> str:
        return user.full_name or "Unnamed member"


class ReplySerializer(serializers.ModelSerializer):
    author = DiscussionAuthorSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Reply
        fields = ["id", "discussion", "author", "body", "is_answer", "created_at", "updated_at"]
        read_only_fields = ["id", "discussion", "is_answer", "created_at", "updated_at"]


class DiscussionSerializer(serializers.ModelSerializer):
    course = serializers.SlugRelatedField(slug_field="slug", queryset=Course.objects.all())
    lesson = serializers.PrimaryKeyRelatedField(
        queryset=Lesson.objects.select_related("module"), allow_null=True, required=False
    )
    lesson_title = serializers.CharField(source="lesson.title", read_only=True, default=None)
    author = DiscussionAuthorSerializer(read_only=True, allow_null=True)
    reply_count = serializers.IntegerField(read_only=True, default=0)
    is_answered = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = Discussion
        fields = [
            "id",
            "course",
            "lesson",
            "lesson_title",
            "author",
            "title",
            "body",
            "pinned",
            "locked",
            "reply_count",
            "is_answered",
            "last_activity_at",
            "created_at",
        ]
        read_only_fields = ["id", "last_activity_at", "created_at"]

    def validate_course(self, course):
        if self.instance and course != self.instance.course:
            raise serializers.ValidationError("A discussion cannot move to another course.")
        if not course.can_access_content(self.context["request"].user):
            raise PermissionDenied("Enroll in the course to join its discussions.")
        return course

    def validate(self, attrs):
        user = self.context["request"].user
        course = attrs.get("course") or self.instance.course
        lesson = attrs.get("lesson")
        if lesson and lesson.module.course_id != course.pk:
            raise serializers.ValidationError({"lesson": "That lesson is in another course."})
        if {"pinned", "locked"} & attrs.keys() and not course.is_managed_by(user):
            raise PermissionDenied("Only course staff can pin or lock a discussion.")
        # Staff moderate by locking or deleting; they never rewrite someone's words.
        edits_text = self.instance and {"title", "body", "lesson"} & attrs.keys()
        if edits_text and self.instance.author_id != user.pk:
            raise PermissionDenied("Only the author can edit this discussion.")
        return attrs


class DiscussionDetailSerializer(DiscussionSerializer):
    replies = ReplySerializer(many=True, read_only=True)
    can_moderate = serializers.SerializerMethodField()

    class Meta(DiscussionSerializer.Meta):
        fields = [*DiscussionSerializer.Meta.fields, "can_moderate", "replies"]

    @extend_schema_field(bool)
    def get_can_moderate(self, discussion) -> bool:
        return discussion.course.is_managed_by(self.context["request"].user)
