from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Discussion(TimeStampedModel):
    """A question or topic in a course, optionally tied to one lesson."""

    course = models.ForeignKey(
        "courses.Course", on_delete=models.CASCADE, related_name="discussions"
    )
    lesson = models.ForeignKey(
        "courses.Lesson",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="discussions",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="discussions"
    )
    title = models.CharField(max_length=160)
    body = models.TextField(max_length=10_000)
    pinned = models.BooleanField(default=False)
    locked = models.BooleanField(default=False, help_text="Only course staff can reply.")
    last_activity_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-pinned", "-last_activity_at"]
        indexes = [
            models.Index(
                fields=["course", "-pinned", "-last_activity_at"], name="discussion_list_idx"
            )
        ]

    def __str__(self) -> str:
        return self.title


class Reply(TimeStampedModel):
    discussion = models.ForeignKey(Discussion, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="discussion_replies",
    )
    body = models.TextField(max_length=10_000)
    is_answer = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name_plural = "replies"
        constraints = [
            models.UniqueConstraint(
                fields=["discussion"], condition=Q(is_answer=True), name="one_answer_per_discussion"
            )
        ]

    def __str__(self) -> str:
        return f"Reply {self.pk} to {self.discussion_id}"
