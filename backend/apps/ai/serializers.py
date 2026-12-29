from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.assessments.models import Submission
from apps.courses.models import Course, Lesson

from .models import AIJob, TutorMessage, TutorThread


class CourseOutlineInput(serializers.Serializer):
    topic = serializers.CharField(min_length=3, max_length=200)
    level = serializers.ChoiceField(choices=Course.Level.choices, default=Course.Level.BEGINNER)
    weeks = serializers.IntegerField(min_value=1, max_value=12, default=4)
    audience = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    goals = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    course = serializers.SlugRelatedField(
        slug_field="slug", queryset=Course.objects.all(), required=False, allow_null=True
    )


class QuizInput(serializers.Serializer):
    lesson = serializers.PrimaryKeyRelatedField(
        queryset=Lesson.objects.select_related("module__course")
    )
    num_questions = serializers.IntegerField(min_value=1, max_value=10, default=5)
    save_as_draft = serializers.BooleanField(default=True)


class GradingInput(serializers.Serializer):
    submission = serializers.PrimaryKeyRelatedField(
        queryset=Submission.objects.select_related("assignment__course")
    )


INPUT_SERIALIZERS = {
    AIJob.Kind.COURSE_OUTLINE: CourseOutlineInput,
    AIJob.Kind.QUIZ: QuizInput,
    AIJob.Kind.GRADING: GradingInput,
}


class AIJobSerializer(serializers.ModelSerializer):
    duration_ms = serializers.IntegerField(read_only=True)
    course = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = AIJob
        fields = [
            "id",
            "kind",
            "status",
            "input",
            "result",
            "trace",
            "error",
            "provider",
            "course",
            "created_at",
            "started_at",
            "finished_at",
            "duration_ms",
        ]
        read_only_fields = fields


class AIJobCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=AIJob.Kind.choices)
    input = serializers.DictField()

    def validate(self, attrs):
        user = self.context["request"].user
        if not (user.is_instructor or user.is_admin):
            raise PermissionDenied("AI Studio is available to instructors and administrators.")

        inner = INPUT_SERIALIZERS[attrs["kind"]](data=attrs["input"])
        inner.is_valid(raise_exception=True)
        data = dict(inner.validated_data)

        course = None
        if attrs["kind"] == AIJob.Kind.COURSE_OUTLINE:
            course = data.pop("course", None)
            if course:
                data["course"] = course.slug
        elif attrs["kind"] == AIJob.Kind.QUIZ:
            lesson = data.pop("lesson")
            course = lesson.module.course
            data["lesson"] = lesson.pk
        elif attrs["kind"] == AIJob.Kind.GRADING:
            submission = data.pop("submission")
            course = submission.assignment.course
            data["submission"] = submission.pk

        if course is not None and not course.is_managed_by(user):
            raise PermissionDenied("You can only run AI tools on courses you teach.")
        attrs["input"] = data
        attrs["course"] = course
        return attrs


class TutorMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = TutorMessage
        fields = ["id", "role", "content", "citations", "trace", "intent", "created_at"]
        read_only_fields = fields


class TutorThreadSerializer(serializers.ModelSerializer):
    course = serializers.SlugRelatedField(slug_field="slug", queryset=Course.objects.all())
    course_title = serializers.CharField(source="course.title", read_only=True)
    message_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = TutorThread
        fields = [
            "id",
            "course",
            "course_title",
            "title",
            "message_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "title", "created_at", "updated_at"]

    def validate_course(self, course):
        if not course.can_access_content(self.context["request"].user):
            raise PermissionDenied("Enroll in this course to use its tutor.")
        return course


class TutorThreadDetailSerializer(TutorThreadSerializer):
    messages = TutorMessageSerializer(many=True, read_only=True)

    class Meta(TutorThreadSerializer.Meta):
        fields = [*TutorThreadSerializer.Meta.fields, "messages"]


class TutorAskSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=4000, trim_whitespace=True)
