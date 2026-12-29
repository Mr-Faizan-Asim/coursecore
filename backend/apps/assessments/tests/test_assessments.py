from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assessments.models import Assignment, PublishStatus, Submission

pytestmark = pytest.mark.django_db


def test_students_only_see_published_assignments(
    client_for, student, instructor, course, assignment, enrollment
):
    Assignment.objects.create(
        course=course, title="Hidden", description="d", status=PublishStatus.DRAFT
    )
    student_view = client_for(student).get(f"/api/assignments/?course={course.slug}").json()
    assert [a["title"] for a in student_view["results"]] == [assignment.title]
    staff_view = client_for(instructor).get(f"/api/assignments/?course={course.slug}").json()
    assert staff_view["count"] == 2


def test_submit_requires_enrollment(client_for, other_student, assignment):
    response = client_for(other_student).post(
        f"/api/assignments/{assignment.pk}/submit/", {"content": "hi"}
    )
    assert response.status_code in (403, 404)


def test_submit_resubmit_and_notify(
    client_for, student, instructor, assignment, enrollment, django_capture_on_commit_callbacks
):
    client = client_for(student)
    with django_capture_on_commit_callbacks(execute=True):
        first = client.post(f"/api/assignments/{assignment.pk}/submit/", {"content": "v1"})
    assert first.status_code == 201, first.json()
    assert instructor.notifications.filter(kind="submission").count() == 1

    second = client.post(f"/api/assignments/{assignment.pk}/submit/", {"content": "v2"})
    assert second.json()["id"] == first.json()["id"]
    assert Submission.objects.get().content == "v2"

    listing = client.get("/api/assignments/").json()["results"][0]
    assert listing["my_submission"]["status"] == "submitted"
    assert (
        client.post(f"/api/assignments/{assignment.pk}/submit/", {"content": "  "}).status_code
        == 400
    )


def test_grading_flow(
    client_for,
    student,
    instructor,
    other_instructor,
    assignment,
    enrollment,
    django_capture_on_commit_callbacks,
):
    sub = Submission.objects.create(assignment=assignment, student=student, content="Answer")
    url = f"/api/submissions/{sub.pk}/grade/"
    assert client_for(student).post(url, {"score": 50}).status_code in (403, 404)
    assert client_for(other_instructor).post(url, {"score": 50}).status_code == 404
    assert client_for(instructor).post(url, {"score": 51}).status_code == 400

    with django_capture_on_commit_callbacks(execute=True):
        ok = client_for(instructor).post(url, {"score": "42.5", "feedback": "Nice"})
    assert ok.status_code == 200, ok.json()
    assert ok.json()["status"] == "graded" and ok.json()["score"] == "42.50"
    assert student.notifications.filter(kind="graded").exists()

    resubmit = client_for(student).post(
        f"/api/assignments/{assignment.pk}/submit/", {"content": "x"}
    )
    assert resubmit.status_code == 400


def test_submission_visibility(
    client_for, student, other_student, instructor, assignment, enrollment
):
    Submission.objects.create(assignment=assignment, student=student, content="mine")
    assert client_for(student).get("/api/submissions/").json()["count"] == 1
    assert client_for(other_student).get("/api/submissions/").json()["count"] == 0
    assert client_for(instructor).get("/api/submissions/?status=submitted").json()["count"] == 1


def test_submission_is_late(assignment, student):
    assignment.due_at = timezone.now() - timedelta(days=1)
    assignment.save()
    sub = Submission.objects.create(assignment=assignment, student=student, content="late")
    assert sub.is_late and assignment.is_overdue


def test_quiz_hides_answers_from_learners(client_for, student, instructor, quiz, enrollment):
    learner = client_for(student).get(f"/api/quizzes/{quiz.pk}/").json()
    assert "correct_index" not in learner["questions"][0]
    staff = client_for(instructor).get(f"/api/quizzes/{quiz.pk}/").json()
    assert staff["questions"][0]["correct_index"] == 1


def test_quiz_attempt_scoring(client_for, student, quiz, enrollment):
    client = client_for(student)
    wrong_len = client.post(f"/api/quizzes/{quiz.pk}/attempt/", {"answers": [1]}, format="json")
    assert wrong_len.status_code == 400
    response = client.post(f"/api/quizzes/{quiz.pk}/attempt/", {"answers": [1, 0]}, format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["attempt"]["score"] == 50.0 and body["attempt"]["passed"] is False
    assert [r["is_correct"] for r in body["review"]] == [True, False]
    listing = client.get("/api/quizzes/").json()["results"][0]
    assert listing["best_score"] == 50.0 and listing["question_count"] == 2
    assert client.get(f"/api/quizzes/{quiz.pk}/attempts/").json()["count"] == 1


def test_quiz_crud_with_nested_questions(client_for, instructor, student, course):
    payload = {
        "course": course.slug,
        "title": "New quiz",
        "status": "draft",
        "questions": [
            {"prompt": "2+2?", "choices": ["3", "4"], "correct_index": 1},
            {"prompt": "Sky?", "choices": ["blue", "green", "red"], "correct_index": 0},
        ],
    }
    created = client_for(instructor).post("/api/quizzes/", payload, format="json")
    assert created.status_code == 201, created.json()
    quiz_id = created.json()["id"]
    bad = client_for(instructor).patch(
        f"/api/quizzes/{quiz_id}/",
        {"questions": [{"prompt": "x", "choices": ["a", "b"], "correct_index": 5}]},
        format="json",
    )
    assert bad.status_code == 400
    updated = client_for(instructor).patch(
        f"/api/quizzes/{quiz_id}/",
        {"questions": [{"prompt": "Only", "choices": ["a", "b"], "correct_index": 0}]},
        format="json",
    )
    assert len(updated.json()["questions"]) == 1
    assert client_for(student).post("/api/quizzes/", payload, format="json").status_code == 403


def test_draft_quiz_not_attemptable(client_for, student, quiz, enrollment):
    quiz.status = PublishStatus.DRAFT
    quiz.save()
    response = client_for(student).post(
        f"/api/quizzes/{quiz.pk}/attempt/", {"answers": [1, 1]}, format="json"
    )
    assert response.status_code == 404
