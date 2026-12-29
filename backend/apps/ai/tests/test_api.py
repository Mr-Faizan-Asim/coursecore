import pytest

from apps.ai.models import AIJob, TutorMessage
from apps.assessments.models import Quiz, Submission
from apps.courses.models import Lesson

pytestmark = pytest.mark.django_db


@pytest.fixture
def run_jobs(django_capture_on_commit_callbacks):
    """Execute on_commit callbacks (and therefore eager Celery tasks) inside the test."""

    def _post(client, payload):
        with django_capture_on_commit_callbacks(execute=True):
            response = client.post("/api/ai/jobs/", payload, format="json")
        return response

    return _post


def test_status_and_graphs(client_for, student):
    client = client_for(student)
    status = client.get("/api/ai/status/").json()
    assert status["offline"] is True and len(status["agents"]) == 4
    assert "tutor" in client.get("/api/ai/graphs/").json()


def test_outline_job_runs_and_notifies(client_for, instructor, run_jobs, draft_course):
    client = client_for(instructor)
    response = run_jobs(
        client,
        {
            "kind": "course_outline",
            "input": {
                "topic": "Terraform",
                "level": "intermediate",
                "weeks": 3,
                "course": draft_course.slug,
            },
        },
    )
    assert response.status_code == 202, response.json()
    job = client.get(f"/api/ai/jobs/{response.json()['id']}/").json()
    assert job["status"] == "succeeded", job["error"]
    assert job["course"] == draft_course.slug
    assert len(job["result"]["outline"]["modules"]) == 3
    assert job["trace"][0]["node"] == "analyze_brief"
    assert job["duration_ms"] is not None
    assert instructor.notifications.filter(kind="ai_job").exists()
    assert client.get("/api/ai/jobs/?kind=course_outline").json()["count"] == 1


def test_students_cannot_use_ai_studio(client_for, student, run_jobs):
    response = run_jobs(client_for(student), {"kind": "course_outline", "input": {"topic": "Rust"}})
    assert response.status_code == 403


def test_job_input_validation(client_for, instructor, run_jobs):
    response = run_jobs(client_for(instructor), {"kind": "course_outline", "input": {"topic": "x"}})
    assert response.status_code == 400
    response = run_jobs(client_for(instructor), {"kind": "nope", "input": {}})
    assert response.status_code == 400


def test_quiz_job_saves_draft_quiz(client_for, instructor, course, run_jobs):
    lesson = Lesson.objects.get(title="Health probes")
    response = run_jobs(
        client_for(instructor), {"kind": "quiz", "input": {"lesson": lesson.pk, "num_questions": 2}}
    )
    job = AIJob.objects.get(pk=response.json()["id"])
    assert job.status == AIJob.Status.SUCCEEDED, job.error
    quiz = Quiz.objects.get(pk=job.result["quiz_id"])
    assert quiz.status == "draft" and quiz.lesson == lesson
    assert quiz.questions.count() == len(job.result["quiz"]["questions"]) >= 1


def test_ai_jobs_respect_course_ownership(client_for, other_instructor, course, run_jobs):
    lesson = Lesson.objects.filter(module__course=course).first()
    response = run_jobs(
        client_for(other_instructor), {"kind": "quiz", "input": {"lesson": lesson.pk}}
    )
    assert response.status_code == 403


def test_grading_job(client_for, instructor, student, assignment, enrollment, run_jobs):
    sub = Submission.objects.create(
        assignment=assignment,
        student=student,
        content="I used a multi-stage build with a non-root user and a health check.",
    )
    response = run_jobs(
        client_for(instructor), {"kind": "grading", "input": {"submission": sub.pk}}
    )
    job = AIJob.objects.get(pk=response.json()["id"])
    suggestion = job.result["suggestion"]
    assert 0 <= suggestion["suggested_score"] <= assignment.max_points
    assert [c["criterion"] for c in suggestion["criteria"]] == [
        "Multi-stage build",
        "Non-root user",
        "Health check",
    ]


def test_failed_job_records_error(client_for, instructor, course, run_jobs, monkeypatch):
    from apps.ai import services

    def boom(job, llm):
        raise RuntimeError("kaboom")

    monkeypatch.setitem(services.RUNNERS, AIJob.Kind.COURSE_OUTLINE, boom)
    response = run_jobs(
        client_for(instructor), {"kind": "course_outline", "input": {"topic": "Golang"}}
    )
    job = AIJob.objects.get(pk=response.json()["id"])
    assert job.status == AIJob.Status.FAILED and "kaboom" in job.error


def test_tutor_thread_lifecycle(client_for, student, other_student, course, enrollment):
    client = client_for(student)
    assert (
        client_for(other_student)
        .post("/api/ai/tutor/threads/", {"course": course.slug})
        .status_code
        == 403
    )
    thread = client.post("/api/ai/tutor/threads/", {"course": course.slug}).json()
    reply = client.post(
        f"/api/ai/tutor/threads/{thread['id']}/messages/", {"content": "What is a readiness probe?"}
    )
    assert reply.status_code == 201, reply.json()
    body = reply.json()
    assert body["role"] == "assistant" and body["citations"]
    assert body["trace"][-1]["node"] == "generate_answer"

    detail = client.get(f"/api/ai/tutor/threads/{thread['id']}/").json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert detail["title"].startswith("What is a readiness probe")
    assert (
        client.get(f"/api/ai/tutor/threads/?course={course.slug}").json()["results"][0][
            "message_count"
        ]
        == 2
    )
    assert (
        client_for(other_student).get(f"/api/ai/tutor/threads/{thread['id']}/").status_code == 404
    )
    assert client.delete(f"/api/ai/tutor/threads/{thread['id']}/").status_code == 204
    assert TutorMessage.objects.count() == 0


def test_tutor_survives_graph_errors(client_for, student, course, enrollment, monkeypatch):
    from apps.ai import services

    def broken(llm):
        raise RuntimeError("graph exploded")

    thread = client_for(student).post("/api/ai/tutor/threads/", {"course": course.slug}).json()
    monkeypatch.setitem(services.GRAPH_BUILDERS, "tutor", broken)
    reply = client_for(student).post(
        f"/api/ai/tutor/threads/{thread['id']}/messages/", {"content": "hi"}
    )
    assert reply.status_code == 201
    assert "ran into a problem" in reply.json()["content"]
