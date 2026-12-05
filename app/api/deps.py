from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_access_token
from app.domain.entities import AdminUser
from app.repositories.audit_log_repository import InMemoryAuditLogRepository
from app.services.audit_log_service import AuditLogService
from app.services.auth_service import AuthService
from app.services.product_service import ProductService

bearer = HTTPBearer(auto_error=False)

_product_repo: Any = None
_user_repo: Any = None
_inventory_repo: Any = None
_payment_repo: Any = None
_staff_repo: Any = None
_setting_repo: Any = None
_slides_repo: Any = None
_categories_repo: Any = None
_roles_repo: Any = None
_pages_repo: Any = None
_groups_repo: Any = None
_types_repo: Any = None
_lines_repo: Any = None
_faqs_repo: Any = None
_reviews_repo: Any = None
_location_repo: Any = None
_audit_log_repo: Any = None
_order_repo: Any = None
_checkout_session_repo: Any = None
_order_status_repo: Any = None


def configure_repositories(
    products: Any,
    users: Any,
    inventory: Any = None,
    payments: Any = None,
    staff_users: Any = None,
    settings: Any = None,
    slides: Any = None,
    categories: Any = None,
    roles: Any = None,
    pages: Any = None,
    groups: Any = None,
    types: Any = None,
    lines: Any = None,
    faqs: Any = None,
    reviews: Any = None,
    locations: Any = None,
    audit_logs: Any = None,
    orders: Any = None,
    checkout_sessions: Any = None,
    order_statuses: Any = None,
) -> None:
    """
    Register repository implementations for dependency injection.

    @param products: Product repository instance
    @param users: Auth user repository instance
    @param inventory: Inventory repository instance
    @param payments: Payments repository instance
    @param staff_users: Staff users repository instance
    @param settings: Settings repository instance
    @param slides: Slides repository instance
    @param categories: Categories repository instance
    @param roles: Roles repository instance
    @param pages: Content pages repository instance
    @param groups: Product groups repository instance
    @param types: Product types repository instance
    @param lines: Product lines repository instance
    @param faqs: FAQ items repository instance
    @param reviews: Product reviews repository instance
    @param locations: Location catalog + customer addresses repository
    @param audit_logs: Audit log repository instance
    @param orders: Storefront orders repository instance
    @param checkout_sessions: Pending checkout session repository
    @param order_statuses: Order status catalog repository
    @return: None
    """
    global _product_repo, _user_repo, _inventory_repo, _payment_repo, _staff_repo, _setting_repo, _slides_repo, _categories_repo, _roles_repo, _pages_repo, _groups_repo, _types_repo, _lines_repo, _faqs_repo, _reviews_repo, _location_repo, _audit_log_repo, _order_repo, _checkout_session_repo, _order_status_repo
    from app.repositories.checkout_session_repository import InMemoryCheckoutSessionRepository
    from app.repositories.order_repository import InMemoryOrderRepository
    from app.repositories.order_status_repository import InMemoryOrderStatusRepository

    _product_repo = products
    _user_repo = users
    _inventory_repo = inventory
    _payment_repo = payments
    _staff_repo = staff_users
    _setting_repo = settings
    _slides_repo = slides
    _categories_repo = categories
    _roles_repo = roles
    _pages_repo = pages
    _groups_repo = groups
    _types_repo = types
    _lines_repo = lines
    _faqs_repo = faqs
    _reviews_repo = reviews
    _location_repo = locations
    _audit_log_repo = audit_logs if audit_logs is not None else InMemoryAuditLogRepository()
    _order_repo = orders if orders is not None else InMemoryOrderRepository()
    _checkout_session_repo = (
        checkout_sessions if checkout_sessions is not None else InMemoryCheckoutSessionRepository()
    )
    _order_status_repo = (
        order_statuses if order_statuses is not None else InMemoryOrderStatusRepository()
    )


def get_product_service() -> ProductService:
    """
    Provide a ProductService bound to the configured product repository.

    Soft-delete cascades to inventory and reviews when those repos are configured.

    @return: ProductService instance
    """
    if _product_repo is None:
        raise RuntimeError("Product repository is not configured")
    return ProductService(
        _product_repo,
        inventory_repo=_inventory_repo,
        reviews_repo=_reviews_repo,
    )


def get_auth_service() -> AuthService:
    """
    Provide an AuthService bound to the configured user repository.

    @return: AuthService instance
    """
    if _user_repo is None:
        raise RuntimeError("User repository is not configured")
    return AuthService(_user_repo)


def get_inventory_repo() -> Any:
    """
    @return: Inventory repository
    """
    if _inventory_repo is None:
        raise RuntimeError("Inventory repository is not configured")
    return _inventory_repo


def get_payment_repo() -> Any:
    """
    @return: Payment repository
    """
    if _payment_repo is None:
        raise RuntimeError("Payment repository is not configured")
    return _payment_repo


def get_staff_repo() -> Any:
    """
    @return: Staff users repository
    """
    if _staff_repo is None:
        raise RuntimeError("Staff repository is not configured")
    return _staff_repo


def get_setting_repo() -> Any:
    """
    @return: Settings repository
    """
    if _setting_repo is None:
        raise RuntimeError("Settings repository is not configured")
    return _setting_repo


def get_slides_repo() -> Any:
    """
    @return: Slides repository
    """
    if _slides_repo is None:
        raise RuntimeError("Slides repository is not configured")
    return _slides_repo


def get_categories_repo() -> Any:
    """
    @return: Categories repository
    """
    if _categories_repo is None:
        raise RuntimeError("Categories repository is not configured")
    return _categories_repo


def get_roles_repo() -> Any:
    """
    @return: Roles repository
    """
    if _roles_repo is None:
        raise RuntimeError("Roles repository is not configured")
    return _roles_repo


def get_pages_repo() -> Any:
    """
    @return: Content pages repository
    """
    if _pages_repo is None:
        raise RuntimeError("Pages repository is not configured")
    return _pages_repo


def get_groups_repo() -> Any:
    """
    @return: Product groups repository
    """
    if _groups_repo is None:
        raise RuntimeError("Groups repository is not configured")
    return _groups_repo


def get_types_repo() -> Any:
    """
    @return: Product types repository
    """
    if _types_repo is None:
        raise RuntimeError("Types repository is not configured")
    return _types_repo


def get_lines_repo() -> Any:
    """
    @return: Product lines repository
    """
    if _lines_repo is None:
        raise RuntimeError("Lines repository is not configured")
    return _lines_repo


def get_faqs_repo() -> Any:
    """
    @return: FAQ items repository
    """
    if _faqs_repo is None:
        raise RuntimeError("FAQs repository is not configured")
    return _faqs_repo


def get_reviews_repo() -> Any:
    """
    @return: Product reviews repository
    """
    if _reviews_repo is None:
        raise RuntimeError("Reviews repository is not configured")
    return _reviews_repo


def get_location_repo() -> Any:
    """
    @return: Location catalog + customer addresses repository
    """
    if _location_repo is None:
        raise RuntimeError("Location repository is not configured")
    return _location_repo


def get_audit_log_repo() -> Any:
    """
    @return: Audit log repository
    """
    if _audit_log_repo is None:
        return InMemoryAuditLogRepository()
    return _audit_log_repo


def get_order_repo() -> Any:
    """
    @return: Orders repository
    """
    if _order_repo is None:
        from app.repositories.order_repository import InMemoryOrderRepository

        return InMemoryOrderRepository()
    return _order_repo


def get_checkout_session_repo() -> Any:
    """
    @return: Checkout session repository
    """
    if _checkout_session_repo is None:
        from app.repositories.checkout_session_repository import InMemoryCheckoutSessionRepository

        return InMemoryCheckoutSessionRepository()
    return _checkout_session_repo


def get_order_status_repo() -> Any:
    """
    @return: Order status catalog repository
    """
    if _order_status_repo is None:
        from app.repositories.order_status_repository import InMemoryOrderStatusRepository

        return InMemoryOrderStatusRepository()
    return _order_status_repo


def get_audit_log_service(repo: Any = Depends(get_audit_log_repo)) -> AuditLogService:
    """
    @param repo: Audit log repository
    @return: Audit log service
    """
    return AuditLogService(repo)


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> AdminUser:
    """
    Resolve the authenticated admin from the Bearer JWT.

    @param credentials: HTTP Authorization header credentials
    @return: Authenticated AdminUser entity
    """
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    if _user_repo is None:
        raise RuntimeError("User repository is not configured")
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    user = _user_repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user
