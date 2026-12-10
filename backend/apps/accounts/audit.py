from typing import Optional
from .models import AuditLog, Organization, User


def get_client_ip(request) -> Optional[str]:
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit_log(
    request,
    action: str,
    resource_type: str = "",
    resource_id: str = "",
    organization: Optional[Organization] = None,
    user: Optional[User] = None,
    metadata: Optional[dict] = None,
) -> AuditLog:
    resolved_user = user or (
        request.user if request is not None and getattr(request.user, "is_authenticated", False) else None
    )
    resolved_org = organization or getattr(request, "organization", None)
    return AuditLog.objects.create(
        organization=resolved_org,
        user=resolved_user,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else "",
        ip_address=get_client_ip(request),
        metadata_json=metadata or {},
    )
