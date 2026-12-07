"""Store and resolve customer receipts uploaded from the admin."""

from pathlib import Path

from app.domain.entities import Order

RECEIPTS_DIR = Path(__file__).resolve().parents[2] / "uploads" / "receipts"
ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
MAX_RECEIPT_BYTES = 8 * 1024 * 1024


def save_order_receipt(repo, order_id: int, filename: str, content: bytes) -> Order:
    """
    Persist a receipt file and link it to the order.

    @param repo: Order repository
    @param order_id: Order primary key
    @param filename: Original upload name
    @param content: File bytes
    @return: Updated order
    """
    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValueError("La boleta debe ser PDF o imagen")
    if not content or len(content) > MAX_RECEIPT_BYTES:
        raise ValueError("La boleta supera el tamaño permitido")
    current = repo.get_by_id(int(order_id))
    if not current:
        raise LookupError("Order not found")
    RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{int(order_id)}{suffix}"
    target = RECEIPTS_DIR / stored
    target.write_bytes(content)
    return repo.update(int(order_id), receipt_filename=stored)


def receipt_file(order: Order) -> Path | None:
    """
    @param order: Order that may have a receipt
    @return: Existing file path, or None
    """
    name = str(order.receipt_filename or "").strip()
    if not name or Path(name).name != name:
        return None
    path = RECEIPTS_DIR / name
    if not path.is_file():
        return None
    return path
