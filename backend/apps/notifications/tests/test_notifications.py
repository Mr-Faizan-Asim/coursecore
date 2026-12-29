from datetime import timedelta

import pytest
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.notifications.tasks import send_due_reminders

pytestmark = pytest.mark.django_db


def test_notify_dedupes(student, other_student):
    assert notify([student], kind="system", title="Hi", dedupe_key="k1") == 1
    assert notify([student, other_student], kind="system", title="Hi", dedupe_key="k1") == 1
    assert Notification.objects.count() == 2


def test_due_reminders_target_pending_students(assignment, enrollment, other_student, course):
    assignment.due_at = timezone.now() + timedelta(hours=5)
    assignment.save()
    assert send_due_reminders() == 1
    assert send_due_reminders() == 0  # idempotent
    note = enrollment.user.notifications.get()
    assert note.kind == "due_soon" and course.slug in note.url


def test_notification_endpoints(client_for, student, other_student):
    notify([student], kind="system", title="One")
    notify([student], kind="system", title="Two")
    notify([other_student], kind="system", title="Theirs")
    client = client_for(student)
    assert client.get("/api/notifications/unread-count/").json() == {"count": 2}
    first = client.get("/api/notifications/").json()["results"][0]
    assert client.post(f"/api/notifications/{first['id']}/read/").json()["is_read"] is True
    assert client.get("/api/notifications/?unread=true").json()["count"] == 1
    theirs = Notification.objects.get(user=other_student)
    assert client.post(f"/api/notifications/{theirs.pk}/read/").status_code == 404
    assert client.post("/api/notifications/read-all/").json() == {"updated": 1}
