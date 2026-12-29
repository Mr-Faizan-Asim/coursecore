import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from conftest import PASSWORD

pytestmark = pytest.mark.django_db


def test_register_student_returns_tokens():
    response = APIClient().post(
        "/api/auth/register/",
        {"email": "New@Example.com", "password": "a-Very-good-pass9", "first_name": "Ada"},
    )
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["user"]["email"] == "new@example.com"
    assert body["user"]["role"] == "student"
    assert body["access"] and body["refresh"]


def test_register_rejects_duplicate_and_weak_password(student):
    client = APIClient()
    dup = client.post(
        "/api/auth/register/", {"email": student.email, "password": "a-Very-good-pass9"}
    )
    assert dup.status_code == 400
    assert "email" in dup.json()["error"]["fields"]
    weak = client.post("/api/auth/register/", {"email": "x@example.com", "password": "123"})
    assert weak.status_code == 400


def test_register_cannot_self_assign_admin():
    response = APIClient().post(
        "/api/auth/register/",
        {"email": "evil@example.com", "password": "a-Very-good-pass9", "role": "admin"},
    )
    assert response.status_code == 400


@override_settings(ALLOW_INSTRUCTOR_SIGNUP=False)
def test_instructor_signup_can_be_disabled():
    response = APIClient().post(
        "/api/auth/register/",
        {"email": "t@example.com", "password": "a-Very-good-pass9", "role": "instructor"},
    )
    assert response.status_code == 400


def test_login_returns_user_and_role_claim(instructor):
    response = APIClient().post(
        "/api/auth/token/", {"email": instructor.email.upper(), "password": PASSWORD}
    )
    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["user"]["role"] == "instructor"
    assert body["access"]


def test_login_with_wrong_password(student):
    response = APIClient().post("/api/auth/token/", {"email": student.email, "password": "nope"})
    assert response.status_code == 401


def test_me_get_and_patch(client_for, student):
    client = client_for(student)
    assert client.get("/api/auth/me/").json()["email"] == student.email
    response = client.patch("/api/auth/me/", {"headline": "Learner", "role": "admin"})
    assert response.status_code == 200
    student.refresh_from_db()
    assert student.headline == "Learner"
    assert student.role == User.Role.STUDENT  # role is read-only for self


def test_change_password(client_for, student):
    client = client_for(student)
    bad = client.post(
        "/api/auth/change-password/", {"current_password": "wrong", "new_password": "N3w-pass-123!"}
    )
    assert bad.status_code == 400
    ok = client.post(
        "/api/auth/change-password/",
        {"current_password": PASSWORD, "new_password": "N3w-pass-123!"},
    )
    assert ok.status_code == 204
    student.refresh_from_db()
    assert student.check_password("N3w-pass-123!")


def test_logout_blacklists_refresh_token(student):
    client = APIClient()
    tokens = client.post("/api/auth/token/", {"email": student.email, "password": PASSWORD}).json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}).status_code == 205
    refreshed = APIClient().post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert refreshed.status_code == 401


def test_refresh_rotates_tokens(student):
    client = APIClient()
    tokens = client.post("/api/auth/token/", {"email": student.email, "password": PASSWORD}).json()
    response = client.post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert response.status_code == 200
    assert response.json()["refresh"] != tokens["refresh"]


def test_user_management_is_admin_only(client_for, admin, student):
    assert client_for(student).get("/api/auth/users/").status_code == 403
    response = client_for(admin).get("/api/auth/users/?role=student")
    assert response.status_code == 200
    assert response.json()["count"] == 1


def test_admin_can_promote_but_not_demote_self(client_for, admin, student):
    client = client_for(admin)
    promoted = client.patch(f"/api/auth/users/{student.pk}/", {"role": "instructor"})
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "instructor"
    assert client.patch(f"/api/auth/users/{admin.pk}/", {"is_active": False}).status_code == 400
    assert client.patch(f"/api/auth/users/{admin.pk}/", {"role": "student"}).status_code == 400


def test_user_model_helpers(make_user):
    user = make_user(first_name="Grace", last_name="Hopper")
    assert user.full_name == "Grace Hopper"
    assert str(user) == "Grace Hopper"
    assert user.is_student and not user.is_admin
    with pytest.raises(ValueError):
        User.objects.create_user(email="", password="x")
