import pytest
from django.core.management import call_command

from apps.certificates.models import Certificate
from apps.certificates.services import issue_certificate
from apps.courses import services as course_services
from apps.courses.models import Enrollment, Lesson
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db


def finish(user, course):
    for lesson in Lesson.objects.filter(module__course=course):
        course_services.complete_lesson(user, lesson)


@pytest.fixture
def certificate(course, student, enrollment):
    finish(student, course)
    return Certificate.objects.get(user=student, course=course)


def test_finishing_the_last_lesson_issues_one_certificate(course, student, enrollment):
    lessons = list(Lesson.objects.filter(module__course=course))
    for lesson in lessons[:-1]:
        course_services.complete_lesson(student, lesson)
    assert not Certificate.objects.exists()

    course_services.complete_lesson(student, lessons[-1])
    cert = Certificate.objects.get()
    assert cert.course_title == "Containers 101"
    assert cert.lesson_count == 3
    assert cert.total_minutes == 30
    assert cert.code.startswith("CC-")
    note = Notification.objects.get(user=student, kind="certificate")
    assert note.url == f"/certificates/{cert.code}"


def test_repeating_a_lesson_keeps_the_same_certificate(certificate, course, student):
    lesson = Lesson.objects.filter(module__course=course).first()
    course_services.uncomplete_lesson(student, lesson)
    course_services.complete_lesson(student, lesson)
    assert Certificate.objects.get().code == certificate.code
    assert Notification.objects.filter(kind="certificate").count() == 1


def test_certificate_keeps_the_details_from_issue_time(certificate, course):
    course.title = "Renamed"
    course.save()
    certificate.refresh_from_db()
    assert certificate.course_title == "Containers 101"


def test_anyone_can_verify_without_seeing_private_details(certificate, client_for, student):
    response = client_for().get(f"/api/certificates/verify/{certificate.code.lower()}/")
    assert response.status_code == 200
    assert response.data["is_valid"] is True
    assert response.data["learner_name"] == "Student"
    assert student.email not in str(response.data)
    assert "revoked_reason" not in response.data


def test_verify_ignores_an_expired_session(certificate, client_for):
    client = client_for()
    client.credentials(HTTP_AUTHORIZATION="Bearer expired-token")
    assert client.get(f"/api/certificates/verify/{certificate.code}/").status_code == 200


def test_unknown_code_is_not_found(client_for, db):
    assert client_for().get("/api/certificates/verify/CC-AAAA-BBBB-CCCC/").status_code == 404


def test_a_learner_without_a_name_does_not_leak_their_email(course, make_user):
    learner = make_user(first_name="", last_name="")
    Enrollment.objects.create(user=learner, course=course)
    finish(learner, course)
    assert Certificate.objects.get(user=learner).learner_name == "CourseCore learner"


def test_visibility(certificate, client_for, student, other_student, instructor, other_instructor):
    def codes(user):
        return [c["code"] for c in client_for(user).get("/api/certificates/").data["results"]]

    assert codes(student) == [certificate.code]
    assert codes(instructor) == [certificate.code]
    assert codes(other_student) == []
    assert codes(other_instructor) == []
    mine = client_for(instructor).get("/api/certificates/?mine=true")
    assert mine.data["count"] == 0


def test_only_staff_can_revoke(certificate, client_for, student, instructor):
    url = f"/api/certificates/{certificate.code}/revoke/"
    assert client_for(student).post(url, {"reason": "x"}).status_code == 403
    assert client_for(instructor).post(url, {}).status_code == 400

    response = client_for(instructor).post(url, {"reason": "Shared account"})
    assert response.status_code == 200
    assert client_for(instructor).post(url, {"reason": "Again"}).status_code == 400

    public = client_for().get(f"/api/certificates/verify/{certificate.code}/")
    assert public.data["is_valid"] is False


def test_a_revoked_certificate_is_not_reissued(certificate, enrollment, client_for, instructor):
    client_for(instructor).post(
        f"/api/certificates/{certificate.code}/revoke/", {"reason": "Shared account"}
    )
    enrollment.refresh_from_db()
    again = issue_certificate(enrollment)
    assert again.pk == certificate.pk
    assert not again.is_valid


def test_backfill_command_is_idempotent(certificate, enrollment):
    Certificate.objects.all().delete()
    call_command("issue_certificates")
    call_command("issue_certificates")
    assert Certificate.objects.count() == 1


def test_active_enrollment_gets_nothing(enrollment):
    assert issue_certificate(enrollment) is None
