"""SMTP transactional email sender."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import Settings, get_settings
from app.domain.entities import Order
from app.services.email_templates import (
    render_order_received,
    render_payment_confirmed,
    render_payment_rejected,
    render_refund_issued,
    render_status_changed,
)

logger = logging.getLogger(__name__)


class EmailService:
    """Send storefront transactional emails when SMTP is configured."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def enabled(self) -> bool:
        return bool(self._settings.smtp_host and self._settings.smtp_from_email)

    def _public_url(self) -> str:
        return self._settings.email_public_base_url or self._settings.storefront_base_url

    def send_order_received(self, order: Order) -> bool:
        subject, text, html = render_order_received(
            customer_name=order.customer_name,
            reference=order.reference,
            lines=list(order.lines or []),
            subtotal=order.subtotal,
            shipping=order.shipping,
            tax=order.tax,
            total=order.total,
            status=order.status,
            storefront_url=self._public_url(),
        )
        return self._send(to=order.customer_email, subject=subject, text=text, html=html)

    def send_payment_confirmed(self, order: Order) -> bool:
        subject, text, html = render_payment_confirmed(
            customer_name=order.customer_name,
            reference=order.reference,
            total=order.total,
            lines=list(order.lines or []),
            storefront_url=self._public_url(),
        )
        return self._send(to=order.customer_email, subject=subject, text=text, html=html)

    def send_payment_rejected(self, order: Order) -> bool:
        subject, text, html = render_payment_rejected(
            customer_name=order.customer_name,
            reference=order.reference,
            storefront_url=self._public_url(),
        )
        return self._send(to=order.customer_email, subject=subject, text=text, html=html)

    def send_refund_issued(self, order: Order, *, via_gateway: bool) -> bool:
        subject, text, html = render_refund_issued(
            customer_name=order.customer_name,
            reference=order.reference,
            total=order.total,
            storefront_url=self._public_url(),
            via_gateway=via_gateway,
        )
        return self._send(to=order.customer_email, subject=subject, text=text, html=html)

    def send_status_changed(self, order: Order) -> bool:
        code = order.status_code or order.status
        subject, text, html = render_status_changed(
            customer_name=order.customer_name,
            reference=order.reference,
            status=code,
            total=order.total,
            lines=list(order.lines or []),
            storefront_url=self._public_url(),
        )
        return self._send(to=order.customer_email, subject=subject, text=text, html=html)

    def _send(self, *, to: str, subject: str, text: str, html: str) -> bool:
        recipient = (to or "").strip()
        if not recipient:
            logger.warning("email skipped: empty recipient subject=%s", subject)
            return False
        if not self.enabled or recipient.lower().endswith("@example.com"):
            logger.info("email dry-run to=%s subject=%s", recipient, subject)
            return False

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = f"{self._settings.smtp_from_name} <{self._settings.smtp_from_email}>"
        message["To"] = recipient
        if self._settings.smtp_reply_to:
            message["Reply-To"] = self._settings.smtp_reply_to
        message.set_content(text)
        message.add_alternative(html, subtype="html")

        try:
            with smtplib.SMTP(self._settings.smtp_host, self._settings.smtp_port, timeout=20) as smtp:
                if self._settings.smtp_use_tls:
                    smtp.starttls()
                if self._settings.smtp_username:
                    smtp.login(self._settings.smtp_username, self._settings.smtp_password)
                smtp.send_message(message)
            logger.info("email sent to=%s subject=%s", recipient, subject)
            return True
        except Exception:
            logger.exception("email failed to=%s subject=%s", recipient, subject)
            return False
