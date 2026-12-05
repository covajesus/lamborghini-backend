from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_pages_repo
from app.api.routes.crud_factory import build_crud_router
from app.domain.entities import ContentPage
from app.schemas.admin_resources import ContentPageCreate, ContentPageRead, ContentPageUpdate

admin_router = build_crud_router(
    prefix="/pages",
    tags=["pages"],
    entity_cls=ContentPage,
    create_schema=ContentPageCreate,
    update_schema=ContentPageUpdate,
    read_schema=ContentPageRead,
    get_repo=get_pages_repo,
)

storefront_router = APIRouter(prefix="/storefront", tags=["storefront"])


@storefront_router.get("/pages", response_model=list[ContentPageRead])
def list_storefront_pages(repo=Depends(get_pages_repo)) -> list[ContentPageRead]:
    """
    Public active content pages for the storefront.

    @return: Active content page DTOs ordered by sort_order
    """
    items = [item for item in repo.list() if getattr(item, "active", True)]
    items.sort(key=lambda item: (item.sort_order, item.name))
    return [ContentPageRead.model_validate(item, from_attributes=True) for item in items]


@storefront_router.get("/pages/{slug}", response_model=ContentPageRead)
def get_storefront_page(slug: str, repo=Depends(get_pages_repo)) -> ContentPageRead:
    """
    Public content page by slug.

    @param slug: Page slug
    @return: Content page DTO
    """
    item = next(
        (page for page in repo.list() if page.slug == slug and getattr(page, "active", True)),
        None,
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")
    return ContentPageRead.model_validate(item, from_attributes=True)
