from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from .audit import record_audit_log
from .models import AuditLog, Organization, OrganizationMembership, User
from .permissions import HasOrganizationAccess, IsOrgAdmin, OrganizationScopedMixin
from .serializers import (
    AddOrganizationMemberSerializer,
    AuditLogSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    OrganizationCreateSerializer,
    OrganizationMemberSerializer,
    OrganizationSummarySerializer,
    RegisterSerializer,
    UserProfileSerializer,
)


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, org = serializer.save()
        refresh = RefreshToken.for_user(user)
        record_audit_log(
            request,
            action="USER_REGISTERED",
            resource_type="User",
            resource_id=str(user.id),
            organization=org,
            user=user,
            metadata={"organization_name": org.name},
        )
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserProfileSerializer(user).data,
                "active_organization_id": str(org.id),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        default_membership = (
            OrganizationMembership.objects.filter(user=user, is_default=True).first()
            or OrganizationMembership.objects.filter(user=user).order_by("created_at").first()
        )
        active_org = default_membership.organization if default_membership else None
        record_audit_log(
            request,
            action="USER_LOGIN",
            resource_type="User",
            resource_id=str(user.id),
            organization=active_org,
            user=user,
        )
        return Response(
            {
                "access": serializer.validated_data["access"],
                "refresh": serializer.validated_data["refresh"],
                "user": UserProfileSerializer(user).data,
                "active_organization_id": str(active_org.id) if active_org else None,
            }
        )


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except TokenError:
                pass
        record_audit_log(
            request,
            action="USER_LOGOUT",
            resource_type="User",
            resource_id=str(request.user.id),
        )
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)

    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_audit_log(
            request,
            action="PROFILE_UPDATED",
            resource_type="User",
            resource_id=str(request.user.id),
        )
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password", "updated_at"])
        record_audit_log(
            request,
            action="PASSWORD_CHANGED",
            resource_type="User",
            resource_id=str(request.user.id),
        )
        return Response({"detail": "Password updated successfully."})


class OrganizationListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        memberships = OrganizationMembership.objects.select_related("organization").filter(
            user=request.user
        )
        membership_map = {str(m.organization_id): m for m in memberships}
        orgs = [m.organization for m in memberships]
        return Response(
            OrganizationSummarySerializer(
                orgs, many=True, context={"membership_map": membership_map}
            ).data
        )

    def post(self, request):
        serializer = OrganizationCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        org = serializer.save()
        membership = OrganizationMembership.objects.get(organization=org, user=request.user)
        record_audit_log(
            request,
            action="ORGANIZATION_CREATED",
            resource_type="Organization",
            resource_id=str(org.id),
            organization=org,
        )
        return Response(
            OrganizationSummarySerializer(
                org, context={"membership_map": {str(org.id): membership}}
            ).data,
            status=status.HTTP_201_CREATED,
        )


class OrganizationMemberListCreateView(OrganizationScopedMixin, APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOrgAdmin()]
        return [HasOrganizationAccess()]

    def get(self, request):
        org = self.get_organization()
        members = OrganizationMembership.objects.select_related("user").filter(organization=org)
        return Response(OrganizationMemberSerializer(members, many=True).data)

    def post(self, request):
        org = self.get_organization()
        serializer = AddOrganizationMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_user = User.objects.filter(email=serializer.validated_data["email"]).first()
        if not target_user:
            return Response(
                {"detail": "No registered user found with that email address."},
                status=status.HTTP_404_NOT_FOUND,
            )
        membership, created = OrganizationMembership.objects.update_or_create(
            organization=org,
            user=target_user,
            defaults={"role": serializer.validated_data["role"]},
        )
        record_audit_log(
            request,
            action="ORG_MEMBER_ADDED" if created else "ORG_MEMBER_ROLE_UPDATED",
            resource_type="OrganizationMembership",
            resource_id=str(membership.id),
            organization=org,
            metadata={"target_email": target_user.email, "role": membership.role},
        )
        return Response(
            OrganizationMemberSerializer(membership).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class OrganizationMemberDetailView(OrganizationScopedMixin, APIView):
    permission_classes = [IsOrgAdmin]

    def patch(self, request, member_id):
        org = self.get_organization()
        membership = get_object_or_404(OrganizationMembership, id=member_id, organization=org)
        new_role = request.data.get("role")
        if new_role not in OrganizationMembership.Role.values:
            return Response({"detail": "Invalid role."}, status=status.HTTP_400_BAD_REQUEST)
        if (
            membership.role == OrganizationMembership.Role.ADMIN
            and new_role != OrganizationMembership.Role.ADMIN
            and OrganizationMembership.objects.filter(
                organization=org, role=OrganizationMembership.Role.ADMIN
            ).count()
            <= 1
        ):
            return Response(
                {"detail": "Cannot demote the last administrator of an organization."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        membership.role = new_role
        membership.save(update_fields=["role"])
        record_audit_log(
            request,
            action="ORG_MEMBER_ROLE_UPDATED",
            resource_type="OrganizationMembership",
            resource_id=str(membership.id),
            organization=org,
            metadata={"role": new_role},
        )
        return Response(OrganizationMemberSerializer(membership).data)

    def delete(self, request, member_id):
        org = self.get_organization()
        membership = get_object_or_404(OrganizationMembership, id=member_id, organization=org)
        if (
            membership.role == OrganizationMembership.Role.ADMIN
            and OrganizationMembership.objects.filter(
                organization=org, role=OrganizationMembership.Role.ADMIN
            ).count()
            <= 1
        ):
            return Response(
                {"detail": "Cannot remove the last administrator of an organization."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target_email = membership.user.email
        membership.delete()
        record_audit_log(
            request,
            action="ORG_MEMBER_REMOVED",
            resource_type="OrganizationMembership",
            resource_id=str(member_id),
            organization=org,
            metadata={"target_email": target_email},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuditLogListView(OrganizationScopedMixin, generics.ListAPIView):
    permission_classes = [IsOrgAdmin]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        return self.filter_queryset_by_org(AuditLog.objects.select_related("user").all())
