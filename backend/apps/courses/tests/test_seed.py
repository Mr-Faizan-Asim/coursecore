import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.accounts.models import User
from apps.courses.models import Course, Enrollment

pytestmark = pytest.mark.django_db


@override_settings(DEBUG=True)
def test_seed_demo_is_idempotent_and_resettable():
    call_command("seed_demo")
    assert User.objects.filter(email="admin@coursecore.dev", role="admin").exists()
    assert Course.objects.filter(status="published").count() == 4
    first = Enrollment.objects.count()
    assert first > 0

    call_command("seed_demo")  # second run is a no-op
    assert Enrollment.objects.count() == first

    call_command("seed_demo", "--reset")
    assert Course.objects.count() == 5


def test_seed_refuses_without_debug():
    with pytest.raises(CommandError):
        call_command("seed_demo")
