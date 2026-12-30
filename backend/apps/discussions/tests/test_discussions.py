import pytest

from apps.courses.models import Course, Enrollment, Lesson, Module
from apps.discussions.models import Discussion, Reply
from apps.discussions.tasks import notify_new_discussion, notify_new_reply
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db
URL = "/api/discussions/"


@pytest.fixture
def classmate(course, other_student):
    Enrollment.objects.create(user=other_student, course=course)
    return other_student


@pytest.fixture
def discussion(course, student, enrollment):
    return Discussion.objects.create(
        course=course, author=student, title="Probe timing?", body="How long should it wait?"
    )


@pytest.fixture
def reply(discussion, classmate):
    return Reply.objects.create(discussion=discussion, author=classmate, body="Try 10 seconds.")


def test_learner_asks_about_a_lesson(client_for, student, enrollment, course):
    lesson = Lesson.objects.get(title="Health probes")
    data = {"course": course.slug, "lesson": lesson.pk, "title": "Probes", "body": "Why two?"}
    response = client_for(student).post(URL, data)
    assert response.status_code == 201, response.data
    assert response.data["lesson_title"] == "Health probes"

    listed = client_for(student).get(f"{URL}?course={course.slug}&lesson={lesson.pk}")
    assert [d["title"] for d in listed.data["results"]] == ["Probes"]


def test_outsiders_cannot_read_or_post(client_for, discussion, other_student, course):
    client = client_for(other_student)
    assert client.get(URL).data["count"] == 0
    assert client.get(f"{URL}{discussion.pk}/").status_code == 404
    assert client.post(f"{URL}{discussion.pk}/replies/", {"body": "Hi"}).status_code == 404
    data = {"course": course.slug, "title": "Let me in", "body": "x"}
    assert client.post(URL, data).status_code == 403


def test_learners_lose_access_when_they_leave(client_for, discussion, student, enrollment):
    enrollment.status = Enrollment.Status.DROPPED
    enrollment.save()
    assert client_for(student).get(f"{URL}{discussion.pk}/").status_code == 404


def test_lesson_must_belong_to_the_course(client_for, student, enrollment, course, instructor):
    other = Course.objects.create(title="Other", slug="other", owner=instructor)
    lesson = Lesson.objects.create(module=Module.objects.create(course=other, title="M"), title="L")
    data = {"course": course.slug, "lesson": lesson.pk, "title": "T", "body": "B"}
    response = client_for(student).post(URL, data)
    assert response.status_code == 400
    assert "lesson" in response.data["error"]["fields"]


def test_replies_are_listed_without_email_addresses(client_for, discussion, reply, student):
    response = client_for(student).get(f"{URL}{discussion.pk}/")
    assert response.data["reply_count"] == 1
    assert response.data["replies"][0]["body"] == "Try 10 seconds."
    assert response.data["can_moderate"] is False
    assert "@" not in str(response.data["replies"]) + str(response.data["author"])


def test_replying_moves_a_discussion_to_the_top(client_for, discussion, classmate, course, student):
    newer = Discussion.objects.create(course=course, author=student, title="Newer", body="x")
    client = client_for(classmate)
    assert client.get(URL).data["results"][0]["id"] == newer.pk
    assert client.post(f"{URL}{discussion.pk}/replies/", {"body": "Hi"}).status_code == 201
    assert client.get(URL).data["results"][0]["id"] == discussion.pk


def test_only_staff_pin_and_lock(client_for, discussion, student, classmate, instructor):
    url = f"{URL}{discussion.pk}/"
    assert client_for(student).patch(url, {"pinned": True}).status_code == 403
    assert client_for(instructor).patch(url, {"pinned": True, "locked": True}).status_code == 200
    assert client_for(classmate).post(f"{url}replies/", {"body": "Hi"}).status_code == 403
    assert client_for(instructor).post(f"{url}replies/", {"body": "Closing"}).status_code == 201


def test_only_the_author_edits_words(client_for, discussion, reply, student, classmate, instructor):
    url = f"{URL}{discussion.pk}/"
    assert client_for(classmate).patch(url, {"title": "Mine"}).status_code == 403
    assert client_for(instructor).patch(url, {"body": "Changed"}).status_code == 403
    assert client_for(student).patch(url, {"title": "Probe timing"}).status_code == 200

    reply_url = f"/api/discussion-replies/{reply.pk}/"
    assert client_for(instructor).patch(reply_url, {"body": "Changed"}).status_code == 403
    assert client_for(classmate).patch(reply_url, {"body": "Try 5."}).status_code == 200


def test_deleting(client_for, discussion, reply, student, classmate, instructor):
    assert client_for(classmate).delete(f"{URL}{discussion.pk}/").status_code == 403
    reply_url = f"/api/discussion-replies/{reply.pk}/"
    assert client_for(student).delete(reply_url).status_code == 403
    assert client_for(instructor).delete(reply_url).status_code == 204
    assert client_for(student).delete(f"{URL}{discussion.pk}/").status_code == 204


def test_accepting_an_answer(client_for, discussion, reply, student, classmate, instructor):
    second = Reply.objects.create(discussion=discussion, author=instructor, body="Use startup.")

    def accept(user, target, verb="accept"):
        return client_for(user).post(f"/api/discussion-replies/{target.pk}/{verb}/").status_code

    assert accept(classmate, reply) == 403
    assert accept(student, reply) == 200
    assert accept(instructor, second) == 200  # replaces the first choice
    assert list(Reply.objects.filter(is_answer=True)) == [second]
    assert client_for(student).get(f"{URL}?answered=true").data["count"] == 1
    assert accept(student, second, "unaccept") == 200
    assert client_for(student).get(f"{URL}?answered=false").data["count"] == 1


def test_posting_notifies_the_right_people(
    client_for,
    course,
    student,
    enrollment,
    classmate,
    instructor,
    django_capture_on_commit_callbacks,
):
    with django_capture_on_commit_callbacks(execute=True):
        data = {"course": course.slug, "title": "Help", "body": "Stuck"}
        pk = client_for(student).post(URL, data).data["id"]
    note = Notification.objects.get(kind="discussion")
    assert note.user == instructor
    assert note.url == f"/courses/{course.slug}/discussions/{pk}"

    with django_capture_on_commit_callbacks(execute=True):
        client_for(classmate).post(f"{URL}{pk}/replies/", {"body": "Same here"})
    notified = Notification.objects.filter(title="New reply: Help").values_list("user", flat=True)
    assert list(notified) == [student.pk]


def test_people_who_left_are_not_notified(discussion, reply, enrollment, student):
    enrollment.status = Enrollment.Status.DROPPED
    enrollment.save()
    assert notify_new_reply(reply.pk) == 0
    assert not Notification.objects.filter(user=student).exists()


def test_tasks_ignore_deleted_posts():
    assert notify_new_discussion(0) == 0
    assert notify_new_reply(0) == 0
