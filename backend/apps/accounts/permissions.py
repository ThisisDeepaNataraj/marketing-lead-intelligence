from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied
from .models import OrganizationMembership


def resolve_organization_membership(request) -> OrganizationMembership:
    """Resolve and verify the caller's active OrganizationMembership.

    Uses `X-Organization-ID` header (or `org_id` query param) when supplied,
    falling back to the user's default membership. Rejects any org UUID
    for which the authenticated user does not hold a membership.
    """
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        raise PermissionDenied("Authentication is required.")

    org_id = request.headers.get("X-Organization-ID") or request.query_params.get("org_id")
    qs = OrganizationMembership.objects.select_related("organization").filter(user=user)

    if org_id:
        membership = qs.filter(organization_id=org_id).first()
        if not membership:
            raise PermissionDenied("You do not have access to the requested organization.")
    else:
        membership = qs.filter(is_default=True).first() or qs.order_by("created_at").first()
        if not membership:
            raise PermissionDenied("User does not belong to any organization.")

    request.organization = membership.organization
    request.org_membership = membership
    return membership


class HasOrganizationAccess(permissions.BasePermission):
    allowed_roles: tuple[str, ...] = (
        OrganizationMembership.Role.ADMIN,
        OrganizationMembership.Role.ANALYST,
        OrganizationMembership.Role.REVIEWER,
        OrganizationMembership.Role.VIEWER,
    )

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        membership = resolve_organization_membership(request)
        return membership.role in self.allowed_roles


class IsOrgAdmin(HasOrganizationAccess):
    allowed_roles = (OrganizationMembership.Role.ADMIN,)


class IsOrgAnalystOrAdmin(HasOrganizationAccess):
    allowed_roles = (
        OrganizationMembership.Role.ADMIN,
        OrganizationMembership.Role.ANALYST,
    )


class IsOrgReviewerOrAdmin(HasOrganizationAccess):
    allowed_roles = (
        OrganizationMembership.Role.ADMIN,
        OrganizationMembership.Role.ANALYST,
        OrganizationMembership.Role.REVIEWER,
    )


class OrganizationScopedMixin:
    """Ensures DRF views resolve tenant membership and filter querysets strictly by organization."""

    permission_classes = [HasOrganizationAccess]

    def get_organization(self):
        if not hasattr(self.request, "organization"):
            resolve_organization_membership(self.request)
        return self.request.organization

    def filter_queryset_by_org(self, queryset):
        return queryset.filter(organization=self.get_organization())
