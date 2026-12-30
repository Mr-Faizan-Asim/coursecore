import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel

# No 0/O or 1/I, so a code can be read aloud or typed from paper.
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def generate_code() -> str:
    """Random, unguessable code such as ``CC-7K2M-QX4P-9RTA`` (60 bits)."""

    groups = ["".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(3)]
    return "-".join(["CC", *groups])


class Certificate(TimeStampedModel):
    """Proof that a learner completed a course.

    The names and totals are copied at issue time, so a certificate keeps saying
    what was true that day even if the course or profile changes later.
    """

    code = models.CharField(max_length=20, unique=True, default=generate_code, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="certificates"
    )
    course = models.ForeignKey(
        "courses.Course", null=True, on_delete=models.SET_NULL, related_name="certificates"
    )
    learner_name = models.CharField(max_length=301)
    course_title = models.CharField(max_length=160)
    instructor_name = models.CharField(max_length=301, blank=True)
    lesson_count = models.PositiveIntegerField(default=0)
    total_minutes = models.PositiveIntegerField(default=0)
    issued_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-issued_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "course"], name="unique_certificate")
        ]

    def __str__(self) -> str:
        return f"{self.code} · {self.course_title}"

    @property
    def is_valid(self) -> bool:
        return self.revoked_at is None
