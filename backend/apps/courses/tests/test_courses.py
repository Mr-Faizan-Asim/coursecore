import pytest

from apps.courses.models import Course, Enrollment, Lesson, Module

pytestmark = pytest.mark.django_db


# --- Catalogue & visibility ---------------------------------------------------------


def test_catalog_hides_drafts_from_students(client_for, student, course, draft_course):
    response = client_for(student).get("/api/courses/")
    assert response.status_code == 200
    slugs = [c["slug"] for c in response.json()["results"]]
    assert slugs == [course.slug]
    assert client_for(student).get(f"/api/courses/{draft_course.slug}/").status_code == 404


def test_owner_sees_own_drafts(client_for, instructor, other_instructor, course, draft_course):
    mine = client_for(instructor).get("/api/courses/?scope=teaching").json()["results"]
    assert {c["slug"] for c in mine} == {course.slug, draft_course.slug}
    theirs = client_for(other_instructor).get("/api/courses/").json()["results"]
    assert draft_course.slug not in {c["slug"] for c in theirs}


def test_list_annotations(client_for, student, course, enrollment):
    data = client_for(student).get("/api/courses/").json()["results"][0]
    assert data["lesson_count"] == 3
    assert data["module_count"] == 2
    assert data["student_count"] == 1
    assert data["enrollment_status"] == "active"
    assert data["can_manage"] is False


def test_filters_and_search(client_for, student, course):
    client = client_for(student)
    assert client.get("/api/courses/?category=devops").json()["count"] == 1
    assert client.get("/api/courses/?category=nope").json()["count"] == 0
    assert client.get("/api/courses/?tag=docker").json()["count"] == 1
    assert client.get("/api/courses/?search=containers").json()["count"] == 1
    assert client.get("/api/courses/?scope=enrolled").json()["count"] == 0


def test_detail_includes_modules_and_progress(client_for, student, course, enrollment):
    lesson = Lesson.objects.filter(module__course=course).first()
    client = client_for(student)
    client.post(f"/api/lessons/{lesson.pk}/complete/")
    data = client.get(f"/api/courses/{course.slug}/").json()
    assert [m["title"] for m in data["modules"]] == ["Docker", "Kubernetes"]
    completed = [lsn["completed"] for m in data["modules"] for lsn in m["lessons"]]
    assert completed.count(True) == 1


# --- Authoring ------------------------------------------------------------------------


def test_instructor_creates_course_with_unique_slug(client_for, instructor, course):
    response = client_for(instructor).post(
        "/api/courses/",
        {
            "title": "Containers 101",
            "summary": "Again",
            "level": "advanced",
            "tags": ["K8S", "k8s"],
        },
    )
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["slug"] == "containers-101-2"
    assert body["status"] == "draft"
    assert body["can_manage"] is True
    assert Course.objects.get(slug=body["slug"]).tags == ["k8s"]


def test_student_cannot_create_course(client_for, student):
    assert client_for(student).post("/api/courses/", {"title": "Nope"}).status_code == 403


def test_course_validation(client_for, instructor):
    response = client_for(instructor).post(
        "/api/courses/",
        {
            "title": "Dates",
            "start_date": "2026-05-01",
            "end_date": "2026-04-01",
            "cover_color": "red",
        },
    )
    assert response.status_code == 400
    fields = response.json()["error"]["fields"]
    assert "cover_color" in fields


def test_only_staff_can_update(client_for, other_instructor, instructor, course):
    url = f"/api/courses/{course.slug}/"
    assert client_for(other_instructor).patch(url, {"title": "Hijack"}).status_code == 403
    assert client_for(instructor).patch(url, {"title": "Renamed"}).status_code == 200


def test_co_instructor_can_manage(client_for, other_instructor, course):
    course.instructors.add(other_instructor)
    response = client_for(other_instructor).patch(f"/api/courses/{course.slug}/", {"summary": "x"})
    assert response.status_code == 200


def test_publish_requires_lessons(client_for, instructor, draft_course, course):
    client = client_for(instructor)
    assert client.post(f"/api/courses/{draft_course.slug}/publish/").status_code == 400
    Module.objects.create(course=draft_course, title="M").lessons.create(title="L")
    response = client.post(f"/api/courses/{draft_course.slug}/publish/")
    assert response.status_code == 200
    assert response.json()["status"] == "published"
    assert client.post(f"/api/courses/{course.slug}/archive/").json()["status"] == "archived"


def test_delete_rules(client_for, instructor, other_instructor, course, draft_course, enrollment):
    client = client_for(instructor)
    assert client.delete(f"/api/courses/{course.slug}/").status_code == 400  # has students
    draft_course.instructors.add(other_instructor)
    assert (
        client_for(other_instructor).delete(f"/api/courses/{draft_course.slug}/").status_code == 403
    )
    assert client.delete(f"/api/courses/{draft_course.slug}/").status_code == 204


def test_apply_outline_creates_modules(client_for, instructor, draft_course):
    outline = {
        "description": "Generated",
        "modules": [
            {"title": "Intro", "summary": "s", "lessons": [{"title": "A", "duration_minutes": 20}]},
            {"title": "Deep", "lessons": [{"title": "B"}, {"title": "C", "content": "# hi"}]},
        ],
    }
    response = client_for(instructor).post(
        f"/api/courses/{draft_course.slug}/apply-outline/", {"outline": outline}, format="json"
    )
    assert response.status_code == 201, response.json()
    assert [m["title"] for m in response.json()] == ["Intro", "Deep"]
    assert Lesson.objects.filter(module__course=draft_course).count() == 3
    draft_course.refresh_from_db()
    assert draft_course.description == "Generated"


def test_module_and_lesson_crud_permissions(client_for, instructor, student, course):
    staff = client_for(instructor)
    module = staff.post("/api/modules/", {"course": course.slug, "title": "New"}).json()
    assert module["order"] == 3
    lesson = staff.post("/api/lessons/", {"module": module["id"], "title": "L1", "content": "x"})
    assert lesson.status_code == 201, lesson.json()
    assert (
        client_for(student).post("/api/modules/", {"course": course.slug, "title": "X"}).status_code
        == 403
    )
    assert (
        client_for(student)
        .patch(f"/api/lessons/{lesson.json()['id']}/", {"title": "x"})
        .status_code
        == 403
    )


# --- Enrollment & progress ------------------------------------------------------------


def test_enroll_and_unenroll(client_for, student, course):
    client = client_for(student)
    response = client.post(f"/api/courses/{course.slug}/enroll/")
    assert response.status_code == 201
    assert response.json()["status"] == "active"
    assert client.post(f"/api/courses/{course.slug}/enroll/").status_code == 201  # idempotent
    assert client.post(f"/api/courses/{course.slug}/unenroll/").json()["status"] == "dropped"
    assert client.post(f"/api/courses/{course.slug}/unenroll/").status_code == 400
    assert client.post(f"/api/courses/{course.slug}/enroll/").json()["status"] == "active"


def test_enroll_rules(client_for, instructor, student, other_student, course, draft_course):
    assert client_for(instructor).post(f"/api/courses/{course.slug}/enroll/").status_code == 400
    course.capacity = 1
    course.save()
    assert client_for(student).post(f"/api/courses/{course.slug}/enroll/").status_code == 201
    full = client_for(other_student).post(f"/api/courses/{course.slug}/enroll/")
    assert full.status_code == 400
    assert "full" in full.json()["error"]["message"]


def test_lesson_access_requires_enrollment_except_preview(client_for, student, course):
    client = client_for(student)
    preview = Lesson.objects.get(title="Images and containers")
    locked = Lesson.objects.get(title="Health probes")
    assert client.get(f"/api/lessons/{preview.pk}/").status_code == 200
    assert client.get(f"/api/lessons/{locked.pk}/").status_code == 403
    client.post(f"/api/courses/{course.slug}/enroll/")
    body = client.get(f"/api/lessons/{locked.pk}/").json()
    assert body["content"].startswith("## Probes")
    assert body["previous_lesson"] is not None and body["next_lesson"] is None


def test_progress_completion_cycle(client_for, student, course, enrollment):
    client = client_for(student)
    lessons = list(Lesson.objects.filter(module__course=course))
    for lesson in lessons:
        result = client.post(f"/api/lessons/{lesson.pk}/complete/").json()
    assert result == {"completed": True, "progress": 100.0, "status": "completed"}
    enrollment.refresh_from_db()
    assert enrollment.completed_at is not None
    undo = client.post(f"/api/lessons/{lessons[0].pk}/uncomplete/").json()
    assert undo["status"] == "active" and undo["progress"] == 66.7


def test_progress_requires_enrollment(client_for, other_student, course):
    lesson = Lesson.objects.filter(module__course=course).first()
    assert client_for(other_student).post(f"/api/lessons/{lesson.pk}/complete/").status_code == 403


def test_roster_and_enrollment_visibility(
    client_for, instructor, student, other_instructor, course, enrollment
):
    roster = client_for(instructor).get(f"/api/courses/{course.slug}/students/")
    assert roster.status_code == 200 and roster.json()["count"] == 1
    assert (
        client_for(other_instructor).get(f"/api/courses/{course.slug}/students/").status_code == 403
    )
    assert client_for(student).get("/api/enrollments/").json()["count"] == 1
    assert client_for(other_instructor).get("/api/enrollments/").json()["count"] == 0
    assert (
        client_for(instructor).get(f"/api/enrollments/?course={course.slug}").json()["count"] == 1
    )


def test_my_learning(client_for, student, course, enrollment):
    data = client_for(student).get("/api/my-learning/").json()
    assert [c["slug"] for c in data] == [course.slug]


# --- Announcements & categories -------------------------------------------------------


def test_announcements_flow(
    client_for,
    instructor,
    student,
    other_student,
    course,
    enrollment,
    django_capture_on_commit_callbacks,
):
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(instructor).post(
            "/api/announcements/", {"course": course.slug, "title": "Hello", "body": "Welcome!"}
        )
    assert response.status_code == 201, response.json()
    assert student.notifications.filter(kind="announcement").count() == 1
    assert client_for(student).get(f"/api/announcements/?course={course.slug}").json()["count"] == 1
    assert client_for(other_student).get("/api/announcements/").json()["count"] == 0
    blocked = client_for(student).post(
        "/api/announcements/", {"course": course.slug, "title": "x", "body": "y"}
    )
    assert blocked.status_code == 403


def test_categories_admin_write_only(client_for, admin, student, category, course):
    listing = client_for(student).get("/api/categories/").json()
    assert listing[0]["course_count"] == 1
    assert client_for(student).post("/api/categories/", {"name": "X"}).status_code == 403
    created = client_for(admin).post("/api/categories/", {"name": "Data Science"})
    assert created.status_code == 201 and created.json()["slug"] == "data-science"


def test_enrollment_model_str(enrollment):
    assert "→" in str(enrollment)
    assert enrollment.status == Enrollment.Status.ACTIVE
