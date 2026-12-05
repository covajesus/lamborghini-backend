from typing import Any, Callable, Type
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.deps import (
    bearer,
    get_audit_log_service,
    get_current_admin,
    get_groups_repo,
    get_lines_repo,
    get_types_repo,
)
from app.api.routes.audit_logs import client_ip
from app.core.security import decode_access_token
from app.domain.entities import AdminUser, ProductGroup, ProductLine, ProductType
from app.schemas.catalog_taxonomy import TaxonomyCreate, TaxonomyRead, TaxonomyUpdate
from app.services.audit_log_service import AuditLogService


def _is_admin_token(credentials: HTTPAuthorizationCredentials | None) -> bool:
    if credentials is None:
        return False
    try:
        decode_access_token(credentials.credentials)
        return True
    except ValueError:
        return False


def _sorted(items: list[Any]) -> list[Any]:
    return sorted(items, key=lambda item: (item.sort_order, item.name, item.id))


def build_taxonomy_router(
    *,
    prefix: str,
    tags: list[str],
    entity_cls: Type[Any],
    get_repo: Callable[[], Any],
) -> APIRouter:
    """
    Build CRUD router for a catalog taxonomy table.

    @param prefix: URL prefix
    @param tags: OpenAPI tags
    @param entity_cls: Domain entity type
    @param get_repo: Repository dependency
    @return: APIRouter
    """
    router = APIRouter(prefix=prefix, tags=tags)
    resource_type = prefix.strip("/").replace("/", "_") or "taxonomy"

    @router.get("", response_model=list[TaxonomyRead])
    def list_items(
        include_inactive: bool = Query(default=False),
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
        repo=Depends(get_repo),
    ) -> list[TaxonomyRead]:
        show_all = include_inactive and _is_admin_token(credentials)
        items = repo.list() if show_all else repo.list(active_only=True)
        return [TaxonomyRead.model_validate(item, from_attributes=True) for item in _sorted(items)]

    @router.get("/{item_id}", response_model=TaxonomyRead)
    def get_item(item_id: str, repo=Depends(get_repo)) -> TaxonomyRead:
        item = repo.get_by_id(item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
        return TaxonomyRead.model_validate(item, from_attributes=True)

    @router.post("", response_model=TaxonomyRead, status_code=status.HTTP_201_CREATED)
    def create_item(
        payload: TaxonomyCreate,
        request: Request,
        admin: AdminUser = Depends(get_current_admin),
        repo=Depends(get_repo),
        audit: AuditLogService = Depends(get_audit_log_service),
    ) -> TaxonomyRead:
        data = payload.model_dump()
        data["id"] = data.get("id") or str(uuid4())
        try:
            created = repo.create(entity_cls(**data))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        audit.record(
            action="create",
            resource_type=resource_type,
            resource_id=getattr(created, "id", ""),
            summary=f"Created {resource_type} {getattr(created, 'name', '')}",
            actor=admin,
            ip_address=client_ip(request),
        )
        return TaxonomyRead.model_validate(created, from_attributes=True)

    @router.patch("/{item_id}", response_model=TaxonomyRead)
    def update_item(
        item_id: str,
        payload: TaxonomyUpdate,
        request: Request,
        admin: AdminUser = Depends(get_current_admin),
        repo=Depends(get_repo),
        audit: AuditLogService = Depends(get_audit_log_service),
    ) -> TaxonomyRead:
        changes = payload.model_dump(exclude_unset=True)
        try:
            updated = repo.update(item_id, **changes)
        except KeyError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found") from exc
        audit.record(
            action="update",
            resource_type=resource_type,
            resource_id=item_id,
            summary=f"Updated {resource_type} {getattr(updated, 'name', item_id)}",
            actor=admin,
            metadata={"fields": sorted(changes.keys())},
            ip_address=client_ip(request),
        )
        return TaxonomyRead.model_validate(updated, from_attributes=True)

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_item(
        item_id: str,
        request: Request,
        admin: AdminUser = Depends(get_current_admin),
        repo=Depends(get_repo),
        audit: AuditLogService = Depends(get_audit_log_service),
    ) -> None:
        try:
            repo.delete(item_id)
        except KeyError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found") from exc
        audit.record(
            action="delete",
            resource_type=resource_type,
            resource_id=item_id,
            summary=f"Deleted {resource_type} {item_id}",
            actor=admin,
            ip_address=client_ip(request),
        )

    return router


groups_router = build_taxonomy_router(
    prefix="/groups",
    tags=["groups"],
    entity_cls=ProductGroup,
    get_repo=get_groups_repo,
)
types_router = build_taxonomy_router(
    prefix="/types",
    tags=["types"],
    entity_cls=ProductType,
    get_repo=get_types_repo,
)
lines_router = build_taxonomy_router(
    prefix="/lines",
    tags=["lines"],
    entity_cls=ProductLine,
    get_repo=get_lines_repo,
)
