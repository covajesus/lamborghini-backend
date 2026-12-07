"""Canonical order status codes (EN), Spanish UI labels, and color tips."""

ORDER_STATUS_LABELS_ES: dict[str, str] = {
    "pending": "Pendiente de pago",
    "paid": "Pagado",
    "rejected": "Rechazado",
    "simulated": "Pago simulado",
    "processing": "En proceso",
    "confirmed": "Confirmado",
    "shipped": "Enviado",
    "returned": "Devuelto",
}

# Color tip keys used by admin badges (warning | success | danger | info).
ORDER_STATUS_COLOR_TIPS: dict[str, str] = {
    "pending": "warning",
    "paid": "success",
    "rejected": "danger",
    "simulated": "info",
    "processing": "warning",
    "confirmed": "success",
    "shipped": "info",
    "returned": "danger",
}

# Statuses an admin can set after payment (English codes).
FULFILLMENT_STATUS_CODES: tuple[str, ...] = ("processing", "confirmed", "shipped", "returned")
# Orders that may enter the fulfillment flow.
MUTABLE_ORDER_STATUS_CODES: tuple[str, ...] = (
    "paid",
    "simulated",
    "processing",
    "confirmed",
    "shipped",
)


def order_status_label_es(code: str, fallback: str = "") -> str:
    """
    @param code: Status code (English API value)
    @param fallback: Optional fallback if code unknown
    @return: Spanish label for UI / emails
    """
    key = (code or "").strip().lower()
    if key in ORDER_STATUS_LABELS_ES:
        return ORDER_STATUS_LABELS_ES[key]
    return fallback or (code or "")


def order_status_color_tip(code: str, fallback: str = "info") -> str:
    """
    @param code: Status code
    @param fallback: Default tip when unknown
    @return: Color tip key for UI badges
    """
    key = (code or "").strip().lower()
    return ORDER_STATUS_COLOR_TIPS.get(key, fallback or "info")
