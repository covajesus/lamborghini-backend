from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_audit_log_service, get_auth_service, get_current_admin
from app.api.routes.audit_logs import client_ip
from app.domain.entities import AdminUser
from app.schemas.auth import AdminProfile, LoginRequest, TokenResponse
from app.services.audit_log_service import AuditLogService
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
    audit: AuditLogService = Depends(get_audit_log_service),
) -> TokenResponse:
    try:
        user = service.authenticate(payload.email, payload.password)
    except PermissionError as exc:
        audit.record(
            action="login_failed",
            resource_type="auth",
            summary=f"Failed login for {payload.email}",
            actor_email=payload.email,
            ip_address=client_ip(request),
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials") from exc
    audit.record(
        action="login",
        resource_type="auth",
        summary=f"Admin login {user.email}",
        actor=user,
        ip_address=client_ip(request),
    )
    return TokenResponse(access_token=service.issue_token(user))


@router.get("/me", response_model=AdminProfile)
def me(user: AdminUser = Depends(get_current_admin)) -> AdminProfile:
    return AdminProfile(id=user.id, email=user.email, full_name=user.full_name, role=user.role)
