from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.serializers import UserSummarySerializer
from apps.courses.models import Course, Lesson

from .models import Assignment, Question, Quiz, QuizAttempt, Submission


class _CourseStaffValidationMixin:
    def validate_course(self, course):
        if not course.is_managed_by(self.context["request"].user):
            raise PermissionDenied("Only course staff can manage assessments.")
        return course


# --- Assignments ------------------------------------------------------------------


class SubmissionBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Submission
        fields = ["id", "status", "submitted_at", "score", "feedback", "graded_at"]
        read_only_fields = fields


class AssignmentSerializer(_CourseStaffValidationMixin, serializers.ModelSerializer):
    course = serializers.SlugRelatedField(slug_field="slug", queryset=Course.objects.all())
    course_title = serializers.CharField(source="course.title", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    submission_count = serializers.IntegerField(read_only=True, default=0)
    graded_count = serializers.IntegerField(read_only=True, default=0)
    my_submission = serializers.SerializerMethodField()

    class Meta:
        model = Assignment
        fields = [
            "id",
            "course",
            "course_title",
            "title",
            "description",
            "rubric",
            "due_at",
            "max_points",
            "status",
            "is_overdue",
            "submission_count",
            "graded_count",
            "my_submission",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_my_submission(self, obj) -> dict | None:
        submission = self.context.get("my_submissions", {}).get(obj.pk)
        return SubmissionBriefSerializer(submission).data if submission else None


class SubmissionSerializer(serializers.ModelSerializer):
    student = UserSummarySerializer(read_only=True)
    graded_by = UserSummarySerializer(read_only=True)
    assignment_title = serializers.CharField(source="assignment.title", read_only=True)
    max_points = serializers.IntegerField(source="assignment.max_points", read_only=True)
    course = serializers.CharField(source="assignment.course.slug", read_only=True)
    course_title = serializers.CharField(source="assignment.course.title", read_only=True)
    is_late = serializers.BooleanField(read_only=True)

    class Meta:
        model = Submission
        fields = [
            "id",
            "assignment",
            "assignment_title",
            "course",
            "course_title",
            "student",
            "content",
            "link",
            "status",
            "submitted_at",
            "is_late",
            "score",
            "max_points",
            "feedback",
            "graded_by",
            "graded_at",
        ]
        read_only_fields = fields


class SubmitSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=20000)
    link = serializers.URLField(required=False, allow_blank=True, default="")


class GradeSerializer(serializers.Serializer):
    score = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=0)
    feedback = serializers.CharField(required=False, allow_blank=True, default="", max_length=10000)


# --- Quizzes ------------------------------------------------------------------------


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "prompt", "choices", "correct_index", "explanation", "order"]
        read_only_fields = ["id"]

    def validate_choices(self, value):
        if not isinstance(value, list) or not 2 <= len(value) <= 6:
            raise serializers.ValidationError("Provide between 2 and 6 choices.")
        if any(not isinstance(c, str) or not c.strip() for c in value):
            raise serializers.ValidationError("Choices must be non-empty strings.")
        return [c.strip() for c in value]

    def validate(self, attrs):
        choices = attrs.get("choices", getattr(self.instance, "choices", []))
        idx = attrs.get("correct_index", getattr(self.instance, "correct_index", 0))
        if idx >= len(choices):
            raise serializers.ValidationError(
                {"correct_index": "Must point at one of the choices."}
            )
        return attrs


class PublicQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "prompt", "choices", "order"]
        read_only_fields = fields


class QuizSerializer(_CourseStaffValidationMixin, serializers.ModelSerializer):
    course = serializers.SlugRelatedField(slug_field="slug", queryset=Course.objects.all())
    course_title = serializers.CharField(source="course.title", read_only=True)
    lesson = serializers.PrimaryKeyRelatedField(
        queryset=Lesson.objects.all(), allow_null=True, required=False
    )
    questions = QuestionSerializer(many=True, required=False)
    question_count = serializers.IntegerField(read_only=True, default=0)
    best_score = serializers.FloatField(read_only=True, default=None)

    class Meta:
        model = Quiz
        fields = [
            "id",
            "course",
            "course_title",
            "lesson",
            "title",
            "description",
            "status",
            "pass_score",
            "question_count",
            "best_score",
            "questions",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        lesson = attrs.get("lesson")
        course = attrs.get("course", getattr(self.instance, "course", None))
        if lesson and course and lesson.module.course_id != course.pk:
            raise serializers.ValidationError({"lesson": "Lesson belongs to another course."})
        return attrs

    def _write_questions(self, quiz, questions):
        quiz.questions.all().delete()
        Question.objects.bulk_create(
            [
                Question(quiz=quiz, **{**q, "order": q.get("order") or i + 1})
                for i, q in enumerate(questions)
            ]
        )

    @transaction.atomic
    def create(self, validated_data):
        questions = validated_data.pop("questions", [])
        quiz = Quiz.objects.create(**validated_data)
        self._write_questions(quiz, questions)
        return quiz

    @transaction.atomic
    def update(self, instance, validated_data):
        questions = validated_data.pop("questions", None)
        instance = super().update(instance, validated_data)
        if questions is not None:
            self._write_questions(instance, questions)
        return instance


class PublicQuizSerializer(QuizSerializer):
    """Quiz as seen by a learner — no correct answers or explanations."""

    questions = PublicQuestionSerializer(many=True, read_only=True)

    class Meta(QuizSerializer.Meta):
        read_only_fields = QuizSerializer.Meta.fields


class AttemptInputSerializer(serializers.Serializer):
    answers = serializers.ListField(child=serializers.IntegerField(min_value=0), allow_empty=False)


class QuizAttemptSerializer(serializers.ModelSerializer):
    student = UserSummarySerializer(read_only=True)
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "quiz",
            "quiz_title",
            "student",
            "answers",
            "correct_count",
            "total",
            "score",
            "passed",
            "created_at",
        ]
        read_only_fields = fields
