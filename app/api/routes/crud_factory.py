from typing import Any, Callable, Type

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.api.deps import get_audit_log_service, get_current_admin
from app.api.routes.audit_logs import client_ip
from app.domain.entities import AdminUser
from app.repositories.memory_repository import InMemoryRepository
from app.services.audit_log_service import AuditLogService


def build_crud_router(
    *,
    prefix: str,
    tags: list[str],
    entity_cls: Type[Any],
    create_schema: Type[BaseModel],
    update_schema: Type[BaseModel],
    read_schema: Type[BaseModel],
    get_repo: Callable[[], InMemoryRepository],
) -> APIRouter:
    """
    Build a standard admin CRUD router for an in-memory resource.

    @param prefix: URL prefix
    @param tags: OpenAPI tags
    @param entity_cls: Domain dataclass type
    @param create_schema: Create DTO type
    @param update_schema: Update DTO type
    @param read_schema: Read DTO type
    @param get_repo: Callable returning the repository
    @return: Configured APIRouter
    """
    router = APIRouter(prefix=prefix, tags=tags)
    resource_type = prefix.strip("/").replace("/", "_") or "resource"

    @router.get("", response_model=list[read_schema])
    def list_items(repo: InMemoryRepository = Depends(get_repo), _: object = Depends(get_current_admin)):
        return [read_schema.model_validate(item, from_attributes=True) for item in repo.list()]

    @router.get("/{item_id}", response_model=read_schema)
    def get_item(item_id: int, repo: InMemoryRepository = Depends(get_repo), _: object = Depends(get_current_admin)):
        item = repo.get_by_id(item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
        return read_schema.model_validate(item, from_attributes=True)

    @router.post("", response_model=read_schema, status_code=status.HTTP_201_CREATED)
    def create_item(
        payload: create_schema,
        request: Request,
        repo: InMemoryRepository = Depends(get_repo),
        admin: AdminUser = Depends(get_current_admin),
        audit: AuditLogService = Depends(get_audit_log_service),
    ):
        data = payload.model_dump()
        raw_id = data.pop("id", None)
        if raw_id not in (None, 0, "", "0"):
            data["id"] = int(raw_id)
        try:
            created = repo.create(entity_cls(**data))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        audit.record(
            action="create",
            resource_type=resource_type,
            resource_id=getattr(created, "id", 0) or 0,
            summary=f"Created {resource_type} {getattr(created, 'id', '')}",
            actor=admin,
            metadata={"fields": sorted(data.keys())},
            ip_address=client_ip(request),
        )
        return read_schema.model_validate(created, from_attributes=True)

    @router.patch("/{item_id}", response_model=read_schema)
    def update_item(
        item_id: int,
        payload: update_schema,
        request: Request,
        repo: InMemoryRepository = Depends(get_repo),
        admin: AdminUser = Depends(get_current_admin),
        audit: AuditLogService = Depends(get_audit_log_service),
    ):
        changes = payload.model_dump(exclude_unset=True)
        try:
            updated = repo.update(item_id, **changes)
        except KeyError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found") from exc
        audit.record(
            action="update",
            resource_type=resource_type,
            resource_id=item_id,
            summary=f"Updated {resource_type} {item_id}",
            actor=admin,
            metadata={"fields": sorted(changes.keys())},
            ip_address=client_ip(request),
        )
        return read_schema.model_validate(updated, from_attributes=True)

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_item(
        item_id: int,
        request: Request,
        repo: InMemoryRepository = Depends(get_repo),
        admin: AdminUser = Depends(get_current_admin),
        audit: AuditLogService = Depends(get_audit_log_service),
    ):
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
