from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.deps import bearer, get_current_admin, get_reviews_repo
from app.core.security import decode_access_token
from app.domain.entities import ProductReview
from app.schemas.product_review import ProductReviewCreate, ProductReviewRead, ProductReviewUpdate

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _is_admin_token(credentials: HTTPAuthorizationCredentials | None) -> bool:
    if credentials is None:
        return False
    try:
        decode_access_token(credentials.credentials)
        return True
    except ValueError:
        return False


def _sorted(items: list[ProductReview]) -> list[ProductReview]:
    return sorted(items, key=lambda item: (item.reviewed_at, item.id), reverse=True)


@router.get("", response_model=list[ProductReviewRead])
def list_reviews(
    product_slug: str | None = Query(default=None),
    include_inactive: bool = Query(default=False),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    repo=Depends(get_reviews_repo),
) -> list[ProductReviewRead]:
    show_all = include_inactive and _is_admin_token(credentials)
    items = repo.list() if show_all else repo.list(active_only=True)
    if product_slug:
        slug = product_slug.strip().lower()
        items = [item for item in items if item.product_slug.lower() == slug]
    return [ProductReviewRead.model_validate(item, from_attributes=True) for item in _sorted(items)]


@router.get("/{review_id}", response_model=ProductReviewRead)
def get_review(review_id: int, repo=Depends(get_reviews_repo)) -> ProductReviewRead:
    item = repo.get_by_id(review_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    return ProductReviewRead.model_validate(item, from_attributes=True)


@router.post("", response_model=ProductReviewRead, status_code=status.HTTP_201_CREATED)
def create_review(
    payload: ProductReviewCreate,
    _: object = Depends(get_current_admin),
    repo=Depends(get_reviews_repo),
) -> ProductReviewRead:
    data = payload.model_dump()
    raw_id = data.pop("id", None)
    if raw_id not in (None, 0, "", "0"):
        data["id"] = int(raw_id)
    try:
        created = repo.create(ProductReview(**data))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return ProductReviewRead.model_validate(created, from_attributes=True)


@router.patch("/{review_id}", response_model=ProductReviewRead)
def update_review(
    review_id: int,
    payload: ProductReviewUpdate,
    _: object = Depends(get_current_admin),
    repo=Depends(get_reviews_repo),
) -> ProductReviewRead:
    try:
        updated = repo.update(review_id, **payload.model_dump(exclude_unset=True))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found") from exc
    return ProductReviewRead.model_validate(updated, from_attributes=True)


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_review(
    review_id: int,
    _: object = Depends(get_current_admin),
    repo=Depends(get_reviews_repo),
) -> None:
    try:
        repo.delete(review_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found") from exc
