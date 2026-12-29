import pytest

from apps.assessments.models import Submission
from apps.courses.models import Lesson
from apps.courses.services import complete_lesson

pytestmark = pytest.mark.django_db


def test_student_overview(client_for, student, course, enrollment, assignment):
    complete_lesson(student, Lesson.objects.filter(module__course=course).first())
    data = client_for(student).get("/api/analytics/overview/").json()
    assert data["role"] == "student"
    cards = {c["key"]: c["value"] for c in data["cards"]}
    assert cards["enrolled"] == 1 and cards["progress"] == 33.3
    assert data["upcoming"][0]["title"] == assignment.title
    assert len(data["activity"]) == 14 and data["activity"][-1]["value"] == 1


def test_instructor_overview(client_for, instructor, student, course, enrollment, assignment):
    Submission.objects.create(assignment=assignment, student=student, content="x")
    data = client_for(instructor).get("/api/analytics/overview/").json()
    assert data["role"] == "instructor"
    cards = {c["key"]: c["value"] for c in data["cards"]}
    assert cards == {"courses": 1, "students": 1, "pending": 1, "progress": 0}
    assert data["courses"][0]["slug"] == course.slug
    assert data["to_grade"][0]["assignment"] == assignment.title


def test_admin_overview(client_for, admin, course, enrollment):
    data = client_for(admin).get("/api/analytics/overview/").json()
    assert data["role"] == "admin"
    assert {c["key"] for c in data["cards"]} == {"users", "published", "enrollments", "ai_jobs"}
    assert data["top_courses"][0]["students"] == 1
    assert sum(d["value"] for d in data["activity"]) == 1


def test_course_analytics_staff_only(client_for, instructor, student, course, enrollment, quiz):
    assert client_for(student).get(f"/api/analytics/courses/{course.slug}/").status_code == 403
    data = client_for(instructor).get(f"/api/analytics/courses/{course.slug}/").json()
    assert data["students"] == 1
    assert data["progress_distribution"][0]["value"] == 1
    assert len(data["lesson_completion"]) == 3
    assert data["quizzes"][0]["attempts"] == 0
