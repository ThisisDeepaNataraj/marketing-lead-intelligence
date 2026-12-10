from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from .models import AuditLog, Organization, OrganizationMembership, User


class OrganizationSummarySerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    is_default = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ["id", "name", "slug", "role", "is_default", "created_at"]
        read_only_fields = ["id", "slug", "created_at"]

    def get_role(self, obj):
        membership_map = self.context.get("membership_map", {})
        membership = membership_map.get(str(obj.id))
        return membership.role if membership else None

    def get_is_default(self, obj):
        membership_map = self.context.get("membership_map", {})
        membership = membership_map.get(str(obj.id))
        return membership.is_default if membership else False


class UserProfileSerializer(serializers.ModelSerializer):
    organizations = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "job_title", "created_at", "organizations"]
        read_only_fields = ["id", "email", "created_at", "organizations"]

    def get_organizations(self, obj):
        memberships = OrganizationMembership.objects.select_related("organization").filter(user=obj)
        membership_map = {str(m.organization_id): m for m in memberships}
        orgs = [m.organization for m in memberships]
        return OrganizationSummarySerializer(
            orgs, many=True, context={"membership_map": membership_map}
        ).data


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=200)
    job_title = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    organization_name = serializers.CharField(max_length=200)

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    @transaction.atomic
    def create(self, validated_data):
        org_name = validated_data.pop("organization_name").strip()
        password = validated_data.pop("password")
        user = User.objects.create_user(password=password, **validated_data)
        org = Organization.objects.create(name=org_name)
        OrganizationMembership.objects.create(
            organization=org,
            user=user,
            role=OrganizationMembership.Role.ADMIN,
            is_default=True,
        )
        return user, org


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]
        user = authenticate(username=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account is disabled.")
        refresh = RefreshToken.for_user(user)
        attrs["user"] = user
        attrs["access"] = str(refresh.access_token)
        attrs["refresh"] = str(refresh)
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value: str) -> str:
        validate_password(value, user=self.context["request"].user)
        return value


class OrganizationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        org = Organization.objects.create(name=validated_data["name"].strip())
        OrganizationMembership.objects.create(
            organization=org,
            user=user,
            role=OrganizationMembership.Role.ADMIN,
            is_default=not OrganizationMembership.objects.filter(user=user, is_default=True).exists(),
        )
        return org


class OrganizationMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    job_title = serializers.CharField(source="user.job_title", read_only=True)
    user_id = serializers.UUIDField(source="user.id", read_only=True)

    class Meta:
        model = OrganizationMembership
        fields = ["id", "user_id", "email", "full_name", "job_title", "role", "is_default", "created_at"]
        read_only_fields = ["id", "user_id", "email", "full_name", "job_title", "created_at"]


class AddOrganizationMemberSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=OrganizationMembership.Role.choices)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "user_email",
            "action",
            "resource_type",
            "resource_id",
            "ip_address",
            "metadata_json",
            "created_at",
        ]
