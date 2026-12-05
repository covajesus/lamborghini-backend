from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_audit_log_service, get_current_admin
from app.domain.entities import AdminUser
from app.schemas.audit_log import AuditLogRead
from app.services.audit_log_service import AuditLogService

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


def client_ip(request: Request) -> str:
    """
    @param request: Incoming HTTP request
    @return: Best-effort client IP
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or ""
    return ""


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    actor_email: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    service: AuditLogService = Depends(get_audit_log_service),
    _: AdminUser = Depends(get_current_admin),
) -> list[AuditLogRead]:
    rows = service.list_logs(
        action=action,
        resource_type=resource_type,
        actor_email=actor_email,
        limit=limit,
    )
    return [AuditLogRead.model_validate(row, from_attributes=True) for row in rows]
