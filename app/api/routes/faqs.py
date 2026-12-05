from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.deps import bearer, get_current_admin, get_faqs_repo
from app.core.security import decode_access_token
from app.domain.entities import FaqItem
from app.schemas.faq import FaqCreate, FaqRead, FaqUpdate

router = APIRouter(prefix="/faqs", tags=["faqs"])


def _is_admin_token(credentials: HTTPAuthorizationCredentials | None) -> bool:
    if credentials is None:
        return False
    try:
        decode_access_token(credentials.credentials)
        return True
    except ValueError:
        return False


def _sorted(items: list[FaqItem]) -> list[FaqItem]:
    return sorted(items, key=lambda item: (item.sort_order, item.topic, item.question, item.id))


@router.get("", response_model=list[FaqRead])
def list_faqs(
    include_inactive: bool = Query(default=False),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    repo=Depends(get_faqs_repo),
) -> list[FaqRead]:
    show_all = include_inactive and _is_admin_token(credentials)
    items = repo.list() if show_all else repo.list(active_only=True)
    return [FaqRead.model_validate(item, from_attributes=True) for item in _sorted(items)]


@router.get("/{faq_id}", response_model=FaqRead)
def get_faq(faq_id: int, repo=Depends(get_faqs_repo)) -> FaqRead:
    item = repo.get_by_id(faq_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FAQ not found")
    return FaqRead.model_validate(item, from_attributes=True)


@router.post("", response_model=FaqRead, status_code=status.HTTP_201_CREATED)
def create_faq(
    payload: FaqCreate,
    _: object = Depends(get_current_admin),
    repo=Depends(get_faqs_repo),
) -> FaqRead:
    data = payload.model_dump()
    raw_id = data.pop("id", None)
    if raw_id not in (None, 0, "", "0"):
        data["id"] = int(raw_id)
    try:
        created = repo.create(FaqItem(**data))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return FaqRead.model_validate(created, from_attributes=True)


@router.patch("/{faq_id}", response_model=FaqRead)
def update_faq(
    faq_id: int,
    payload: FaqUpdate,
    _: object = Depends(get_current_admin),
    repo=Depends(get_faqs_repo),
) -> FaqRead:
    try:
        updated = repo.update(faq_id, **payload.model_dump(exclude_unset=True))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FAQ not found") from exc
    return FaqRead.model_validate(updated, from_attributes=True)


@router.delete("/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faq(
    faq_id: int,
    _: object = Depends(get_current_admin),
    repo=Depends(get_faqs_repo),
) -> None:
    try:
        repo.delete(faq_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FAQ not found") from exc
