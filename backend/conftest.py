"""Shared pytest fixtures."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.assessments.models import Assignment, PublishStatus, Question, Quiz
from apps.courses.models import Category, Course, Enrollment, Lesson, Module

PASSWORD = "Sup3r-Secret-pass"


@pytest.fixture
def make_user(db):
    counter = {"n": 0}

    def _make(role: str = User.Role.STUDENT, **extra) -> User:
        counter["n"] += 1
        email = extra.pop("email", f"{role}{counter['n']}@example.com")
        extra.setdefault("first_name", role.title())
        if role == User.Role.ADMIN:
            return User.objects.create_superuser(email=email, password=PASSWORD, **extra)
        return User.objects.create_user(email=email, password=PASSWORD, role=role, **extra)

    return _make


@pytest.fixture
def admin(make_user):
    return make_user(User.Role.ADMIN)


@pytest.fixture
def instructor(make_user):
    return make_user(User.Role.INSTRUCTOR)


@pytest.fixture
def other_instructor(make_user):
    return make_user(User.Role.INSTRUCTOR)


@pytest.fixture
def student(make_user):
    return make_user(User.Role.STUDENT)


@pytest.fixture
def other_student(make_user):
    return make_user(User.Role.STUDENT)


@pytest.fixture
def client_for():
    def _client(user=None) -> APIClient:
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    return _client


@pytest.fixture
def category(db):
    return Category.objects.create(name="DevOps", slug="devops")


LESSON_TEXT = {
    "Images and containers": (
        "## Images\n\nA container image is a read-only template that bundles an application with "
        "its dependencies. A container is a running instance of an image.\n\n## Registries\n\n"
        "Images are stored in registries and pulled by tag."
    ),
    "Health probes": (
        "## Probes\n\nA liveness probe restarts a stuck container. A readiness probe removes a "
        "Pod from Service endpoints until it is ready to serve traffic.\n\n## Autoscaling\n\n"
        "A HorizontalPodAutoscaler adds replicas based on CPU utilisation metrics."
    ),
    "Compose basics": (
        "## Compose\n\nDocker Compose describes multi-container applications in one YAML file. "
        "The depends_on option with a health condition controls startup order between services."
    ),
}


@pytest.fixture
def course(db, instructor, category):
    course = Course.objects.create(
        title="Containers 101",
        slug="containers-101",
        summary="Learn containers",
        owner=instructor,
        category=category,
        status=Course.Status.PUBLISHED,
        tags=["docker"],
    )
    m1 = Module.objects.create(course=course, title="Docker", order=1)
    m2 = Module.objects.create(course=course, title="Kubernetes", order=2)
    Lesson.objects.create(
        module=m1,
        title="Images and containers",
        content=LESSON_TEXT["Images and containers"],
        order=1,
        is_preview=True,
    )
    Lesson.objects.create(
        module=m1, title="Compose basics", content=LESSON_TEXT["Compose basics"], order=2
    )
    Lesson.objects.create(
        module=m2, title="Health probes", content=LESSON_TEXT["Health probes"], order=1
    )
    return course


@pytest.fixture
def draft_course(db, instructor):
    return Course.objects.create(
        title="Secret draft", slug="secret-draft", owner=instructor, status=Course.Status.DRAFT
    )


@pytest.fixture
def enrollment(course, student):
    return Enrollment.objects.create(user=student, course=course)


@pytest.fixture
def assignment(course, instructor):
    return Assignment.objects.create(
        course=course,
        title="Write a Dockerfile",
        description="Write a multi-stage Dockerfile for a Python web application.",
        rubric="- Multi-stage build\n- Non-root user\n- Health check",
        due_at=timezone.now() + timedelta(days=3),
        max_points=50,
        status=PublishStatus.PUBLISHED,
        created_by=instructor,
    )


@pytest.fixture
def quiz(course, instructor):
    quiz = Quiz.objects.create(
        course=course, title="Docker basics", status=PublishStatus.PUBLISHED, created_by=instructor
    )
    Question.objects.create(
        quiz=quiz,
        prompt="Images are…",
        choices=["mutable", "read-only", "VMs", "DNS"],
        correct_index=1,
        order=1,
    )
    Question.objects.create(
        quiz=quiz,
        prompt="Pods are…",
        choices=["nodes", "smallest unit", "images", "ports"],
        correct_index=1,
        order=2,
    )
    return quiz
