"""Canonical order status codes (EN), Spanish UI labels, and color tips."""

ORDER_STATUS_LABELS_ES: dict[str, str] = {
    "pending": "Pendiente de pago",
    "paid": "Pagado",
    "rejected": "Rechazado",
    "simulated": "Pago simulado",
}

# Color tip keys used by admin badges (warning | success | danger | info).
ORDER_STATUS_COLOR_TIPS: dict[str, str] = {
    "pending": "warning",
    "paid": "success",
    "rejected": "danger",
    "simulated": "info",
}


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
