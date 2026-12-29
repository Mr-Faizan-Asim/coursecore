from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.db import models
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Category(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class CourseQuerySet(models.QuerySet):
    def visible_to(self, user):
        """Courses the given user may see in listings and detail views."""

        if not user.is_authenticated:
            return self.filter(status=Course.Status.PUBLISHED)
        if user.is_admin:
            return self
        enrolled = Exists(
            Enrollment.objects.filter(
                course=OuterRef("pk"), user=user, status__in=Enrollment.ACTIVE_STATUSES
            )
        )
        visible = Q(status=Course.Status.PUBLISHED) | (Q(enrolled) & ~Q(status=Course.Status.DRAFT))
        if user.is_instructor:
            visible |= self._teaching_q(user)
        return self.filter(visible)

    def managed_by(self, user):
        """Courses the given user may edit (owner, co-instructor or admin)."""

        if user.is_admin:
            return self
        return self.filter(self._teaching_q(user))

    @staticmethod
    def _teaching_q(user) -> Q:
        co_teaching = Exists(
            Course.instructors.through.objects.filter(course_id=OuterRef("pk"), user_id=user.pk)
        )
        return Q(owner=user) | Q(co_teaching)


class Course(TimeStampedModel):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=80, unique=True)
    summary = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="courses"
    )
    level = models.CharField(max_length=20, choices=Level.choices, default=Level.BEGINNER)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_courses"
    )
    instructors = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="co_taught_courses"
    )
    capacity = models.PositiveIntegerField(null=True, blank=True, help_text="Blank = unlimited")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    cover_color = models.CharField(max_length=7, default="#4f46e5")
    tags = models.JSONField(default=list, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    objects = CourseQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True)
                | Q(start_date__isnull=True)
                | Q(end_date__gte=models.F("start_date")),
                name="course_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return self.title

    def is_managed_by(self, user) -> bool:
        if not user.is_authenticated:
            return False
        if user.is_admin or self.owner_id == user.id:
            return True
        return self.instructors.filter(pk=user.pk).exists()

    def active_enrollment_for(self, user):
        if not user.is_authenticated:
            return None
        return self.enrollments.filter(user=user, status__in=Enrollment.ACTIVE_STATUSES).first()

    def can_access_content(self, user) -> bool:
        return self.is_managed_by(user) or self.active_enrollment_for(user) is not None

    def lessons(self):
        return Lesson.objects.filter(module__course=self)

    def mark_published(self) -> None:
        self.status = self.Status.PUBLISHED
        if not self.published_at:
            self.published_at = timezone.now()


class Module(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField(max_length=160)
    summary = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return f"{self.course.title} · {self.title}"


class Lesson(TimeStampedModel):
    class Kind(models.TextChoices):
        ARTICLE = "article", "Article"
        VIDEO = "video", "Video"
        EXERCISE = "exercise", "Exercise"

    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=160)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ARTICLE)
    content = models.TextField(blank=True, help_text="Markdown")
    video_url = models.URLField(blank=True)
    duration_minutes = models.PositiveIntegerField(default=10)
    order = models.PositiveIntegerField(default=0)
    is_preview = models.BooleanField(
        default=False, help_text="Preview lessons are readable without enrolling."
    )

    class Meta:
        ordering = ["order", "id"]
        indexes = [
            GinIndex(
                SearchVector("title", "content", config="english"),
                name="lesson_search_idx",
            )
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def course(self) -> Course:
        return self.module.course


class Enrollment(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        DROPPED = "dropped", "Dropped"

    ACTIVE_STATUSES = (Status.ACTIVE, Status.COMPLETED)

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments"
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    progress = models.FloatField(default=0.0, help_text="Percent of lessons completed (0-100)")
    completed_at = models.DateTimeField(null=True, blank=True)
    last_accessed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "course"], name="unique_enrollment"),
            models.CheckConstraint(
                condition=Q(progress__gte=0) & Q(progress__lte=100), name="progress_range"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} → {self.course}"


class LessonProgress(TimeStampedModel):
    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="lesson_progress"
    )
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress_records")
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "lesson"], name="unique_lesson_progress")
        ]
        verbose_name_plural = "lesson progress"


class Announcement(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="announcements")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    title = models.CharField(max_length=160)
    body = models.TextField()
    pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ["-pinned", "-created_at"]

    def __str__(self) -> str:
        return self.title
