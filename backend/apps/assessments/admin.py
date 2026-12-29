from django.contrib import admin

from .models import Assignment, Question, Quiz, QuizAttempt, Submission


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "due_at", "max_points", "status"]
    list_filter = ["status", "course"]
    search_fields = ["title", "description"]


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ["assignment", "student", "status", "score", "submitted_at", "graded_at"]
    list_filter = ["status", "assignment__course"]
    search_fields = ["student__email", "assignment__title"]
    raw_id_fields = ["assignment", "student", "graded_by"]


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 0


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "status", "pass_score", "created_at"]
    list_filter = ["status", "course"]
    inlines = [QuestionInline]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ["quiz", "student", "score", "passed", "created_at"]
    list_filter = ["passed", "quiz"]
    raw_id_fields = ["quiz", "student"]
