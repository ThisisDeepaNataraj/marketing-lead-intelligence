import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import AuditLog, Organization, OrganizationMembership, User


@pytest.mark.django_db
def test_register_login_profile_and_logout_flow():
    client = APIClient()

    # Register
    reg_res = client.post(
        reverse("auth-register"),
        {
            "email": "alice@acmemarketing.example",
            "password": "StrongPassword!123",
            "full_name": "Alice Mercer",
            "job_title": "Head of Growth",
            "organization_name": "Acme Growth Co",
        },
        format="json",
    )
    assert reg_res.status_code == 201
    data = reg_res.json()
    assert "access" in data and "refresh" in data
    assert data["user"]["email"] == "alice@acmemarketing.example"
    assert len(data["user"]["organizations"]) == 1
    assert data["user"]["organizations"][0]["role"] == "ADMIN"

    # Login
    login_res = client.post(
        reverse("auth-login"),
        {"email": "alice@acmemarketing.example", "password": "StrongPassword!123"},
        format="json",
    )
    assert login_res.status_code == 200
    tokens = login_res.json()

    # Wrong password fails
    bad_login = client.post(
        reverse("auth-login"),
        {"email": "alice@acmemarketing.example", "password": "wrong-password"},
        format="json",
    )
    assert bad_login.status_code == 400

    # Profile GET & PATCH
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    prof_res = client.get(reverse("auth-profile"))
    assert prof_res.status_code == 200
    assert prof_res.json()["full_name"] == "Alice Mercer"

    patch_res = client.patch(
        reverse("auth-profile"), {"job_title": "VP Marketing"}, format="json"
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["job_title"] == "VP Marketing"

    # Logout blacklists refresh token
    logout_res = client.post(
        reverse("auth-logout"), {"refresh": tokens["refresh"]}, format="json"
    )
    assert logout_res.status_code == 200

    refresh_after = client.post(
        reverse("auth-token-refresh"), {"refresh": tokens["refresh"]}, format="json"
    )
    assert refresh_after.status_code == 401
    assert AuditLog.objects.filter(action="USER_LOGOUT").exists()


@pytest.mark.django_db
def test_organization_isolation_and_rbac():
    user_a = User.objects.create_user(
        email="owner@orgalpha.example", password="Password123!", full_name="Owner Alpha"
    )
    user_b = User.objects.create_user(
        email="viewer@orgbeta.example", password="Password123!", full_name="Viewer Beta"
    )
    org_alpha = Organization.objects.create(name="Org Alpha")
    org_beta = Organization.objects.create(name="Org Beta")
    OrganizationMembership.objects.create(
        organization=org_alpha, user=user_a, role="ADMIN", is_default=True
    )
    OrganizationMembership.objects.create(
        organization=org_beta, user=user_b, role="VIEWER", is_default=True
    )

    client = APIClient()
    client.force_authenticate(user=user_b)

    # User B cannot access Org Alpha via X-Organization-ID header
    cross_res = client.get(
        reverse("org-members"), HTTP_X_ORGANIZATION_ID=str(org_alpha.id)
    )
    assert cross_res.status_code == 403

    # User B (VIEWER) can list own org members, but cannot add a member (ADMIN only)
    own_res = client.get(
        reverse("org-members"), HTTP_X_ORGANIZATION_ID=str(org_beta.id)
    )
    assert own_res.status_code == 200

    add_res = client.post(
        reverse("org-members"),
        {"email": user_a.email, "role": "ANALYST"},
        format="json",
        HTTP_X_ORGANIZATION_ID=str(org_beta.id),
    )
    assert add_res.status_code == 403

    # User A (ADMIN) can add User B to Org Alpha
    client.force_authenticate(user=user_a)
    admin_add = client.post(
        reverse("org-members"),
        {"email": user_b.email, "role": "ANALYST"},
        format="json",
        HTTP_X_ORGANIZATION_ID=str(org_alpha.id),
    )
    assert admin_add.status_code == 201
    assert admin_add.json()["role"] == "ANALYST"
