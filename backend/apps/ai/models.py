import uuid

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class AIJob(TimeStampedModel):
    """A unit of asynchronous agent work, executed by a Celery worker."""

    class Kind(models.TextChoices):
        COURSE_OUTLINE = "course_outline", "Course outline"
        QUIZ = "quiz", "Quiz generation"
        GRADING = "grading", "Grading suggestion"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=30, choices=Kind.choices)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    input = models.JSONField(default=dict)
    result = models.JSONField(null=True, blank=True)
    trace = models.JSONField(default=list, blank=True)
    error = models.TextField(blank=True)
    provider = models.CharField(max_length=40, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_jobs"
    )
    course = models.ForeignKey(
        "courses.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_jobs"
    )
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · {self.status}"

    @property
    def duration_ms(self) -> int | None:
        if self.started_at and self.finished_at:
            return int((self.finished_at - self.started_at).total_seconds() * 1000)
        return None


class TutorThread(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tutor_threads"
    )
    course = models.ForeignKey(
        "courses.Course", on_delete=models.CASCADE, related_name="tutor_threads"
    )
    title = models.CharField(max_length=160, default="New conversation")

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title


class TutorMessage(TimeStampedModel):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    thread = models.ForeignKey(TutorThread, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=Role.choices)
    content = models.TextField()
    citations = models.JSONField(default=list, blank=True)
    trace = models.JSONField(default=list, blank=True)
    intent = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
