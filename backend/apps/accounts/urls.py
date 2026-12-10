from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    AuditLogListView,
    ChangePasswordView,
    LoginView,
    LogoutView,
    OrganizationListCreateView,
    OrganizationMemberDetailView,
    OrganizationMemberListCreateView,
    ProfileView,
    RegisterView,
)

auth_urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("profile/", ProfileView.as_view(), name="auth-profile"),
    path("password/change/", ChangePasswordView.as_view(), name="auth-password-change"),
]

org_urlpatterns = [
    path("", OrganizationListCreateView.as_view(), name="org-list-create"),
    path("members/", OrganizationMemberListCreateView.as_view(), name="org-members"),
    path("members/<uuid:member_id>/", OrganizationMemberDetailView.as_view(), name="org-member-detail"),
    path("audit-logs/", AuditLogListView.as_view(), name="org-audit-logs"),
]
