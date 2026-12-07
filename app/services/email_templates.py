"""HTML email templates for production transactional mail."""

from __future__ import annotations

from html import escape
from typing import Any


def _money(value: int) -> str:
    return f"${int(value):,}".replace(",", ".")


def _rows(lines: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for line in lines:
        name = escape(str(line.get("name") or line.get("product_id") or "Producto"))
        qty = int(line.get("qty") or 1)
        unit = int(line.get("unit_price") or 0)
        total = int(line.get("line_total") or unit * qty)
        parts.append(
            f"""
            <tr>
              <td style="padding:14px 0;border-bottom:1px solid #ececec;font-size:14px;color:#111;">
                <strong style="display:block;font-size:15px;">{name}</strong>
                <span style="color:#666;">Cantidad: {qty}</span>
              </td>
              <td style="padding:14px 0;border-bottom:1px solid #ececec;text-align:right;font-size:14px;color:#111;white-space:nowrap;">
                {_money(total)}
              </td>
            </tr>
            """
        )
    return "".join(parts)


def _shell(*, title: str, preheader: str, body: str, storefront_url: str) -> str:
    home = escape(storefront_url.rstrip("/"))
    logo = f"{home}/logo-lamborghini.svg"
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)}</title>
</head>
<body style="margin:0;padding:0;background:#f4f4f4;font-family:Arial,Helvetica,sans-serif;color:#111;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;">{escape(preheader)}</div>
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f4f4f4;padding:28px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background:#ffffff;border:1px solid #e8e8e8;">
          <tr>
            <td style="background:#0b0b0b;padding:28px 32px;text-align:center;">
              <img src="{logo}" alt="Lamborghini Colección" width="168" style="display:block;margin:0 auto 12px;height:auto;border:0;" />
              <div style="font-size:11px;letter-spacing:0.28em;text-transform:uppercase;color:#c8a96b;">Lamborghini</div>
              <div style="margin-top:8px;font-size:22px;letter-spacing:0.08em;text-transform:uppercase;color:#ffffff;font-weight:700;">Colección</div>
            </td>
          </tr>
          <tr>
            <td style="padding:32px;">
              {body}
            </td>
          </tr>
          <tr>
            <td style="padding:22px 32px;background:#fafafa;border-top:1px solid #ececec;text-align:center;">
              <a href="{home}" style="display:inline-block;padding:12px 22px;background:#0b0b0b;color:#ffffff;text-decoration:none;font-size:12px;letter-spacing:0.14em;text-transform:uppercase;">
                Ir a la tienda
              </a>
              <p style="margin:18px 0 0;font-size:12px;line-height:1.5;color:#777;">
                Automobili Lamborghini · Colección Chile<br/>
                Este correo es informativo sobre tu pedido.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def render_order_received(
    *,
    customer_name: str,
    reference: str,
    lines: list[dict[str, Any]],
    subtotal: int,
    shipping: int,
    tax: int,
    total: int,
    status: str,
    storefront_url: str,
) -> tuple[str, str, str]:
    """
    @return: subject, text body, html body
    """
    subject = f"Pedido recibido · {reference}"
    name = escape(customer_name or "Cliente")
    from app.domain.order_statuses import order_status_label_es

    status_label = order_status_label_es(status, fallback=status)
    body = f"""
      <p style="margin:0 0 8px;font-size:12px;letter-spacing:0.18em;text-transform:uppercase;color:#c8a96b;">Confirmación</p>
      <h1 style="margin:0 0 16px;font-size:26px;line-height:1.2;font-weight:700;">Hola {name}</h1>
      <p style="margin:0 0 22px;font-size:15px;line-height:1.6;color:#333;">
        Recibimos tu pedido <strong>{escape(reference)}</strong>. Estado actual:
        <strong>{escape(status_label)}</strong>.
      </p>
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
        {_rows(lines)}
      </table>
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:18px;">
        <tr>
          <td style="padding:6px 0;font-size:14px;color:#666;">Subtotal</td>
          <td style="padding:6px 0;font-size:14px;text-align:right;">{_money(subtotal)}</td>
        </tr>
        <tr>
          <td style="padding:6px 0;font-size:14px;color:#666;">Envío</td>
          <td style="padding:6px 0;font-size:14px;text-align:right;">{_money(shipping) if shipping else "A calcular"}</td>
        </tr>
        <tr>
          <td style="padding:6px 0;font-size:14px;color:#666;">Impuestos</td>
          <td style="padding:6px 0;font-size:14px;text-align:right;">{_money(tax)}</td>
        </tr>
        <tr>
          <td style="padding:14px 0 0;font-size:16px;font-weight:700;border-top:1px solid #111;">Total</td>
          <td style="padding:14px 0 0;font-size:16px;font-weight:700;text-align:right;border-top:1px solid #111;">{_money(total)}</td>
        </tr>
      </table>
      <p style="margin:24px 0 0;font-size:13px;line-height:1.6;color:#666;">
        Te avisaremos por correo cuando el pago quede confirmado.
      </p>
    """
    html = _shell(
        title=subject,
        preheader=f"Tu pedido {reference} fue registrado.",
        body=body,
        storefront_url=storefront_url,
    )
    text = (
        f"Hola {customer_name},\n\n"
        f"Recibimos tu pedido {reference} (estado: {status_label}).\n"
        f"Total: {_money(total)}\n\n"
        f"Lamborghini Colección Chile\n"
    )
    return subject, text, html


def render_payment_confirmed(
    *,
    customer_name: str,
    reference: str,
    total: int,
    storefront_url: str,
    lines: list[dict[str, Any]] | None = None,
) -> tuple[str, str, str]:
    subject = f"Pago confirmado · {reference}"
    name = escape(customer_name or "Cliente")
    items = _rows(list(lines or []))
    items_block = (
        f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:8px 0 18px;">{items}</table>'
        if items
        else ""
    )
    body = f"""
      <p style="margin:0 0 8px;font-size:12px;letter-spacing:0.18em;text-transform:uppercase;color:#c8a96b;">Pago</p>
      <h1 style="margin:0 0 16px;font-size:26px;line-height:1.2;font-weight:700;">Tu pago ha sido confirmado</h1>
      <p style="margin:0 0 18px;font-size:15px;line-height:1.6;color:#333;">
        Hola {name}, tu pago ha sido confirmado. El pedido <strong>{escape(reference)}</strong>
        por <strong>{_money(total)}</strong> ya está en preparación.
      </p>
      {items_block}
      <p style="margin:0;font-size:14px;line-height:1.6;color:#555;">
        Te avisaremos cuando el estado del pedido cambie. Si necesitas ayuda, responde este correo.
      </p>
    """
    html = _shell(
        title=subject,
        preheader=f"Tu pago ha sido confirmado para {reference}.",
        body=body,
        storefront_url=storefront_url,
    )
    text = (
        f"Hola {customer_name},\n\n"
        f"Tu pago ha sido confirmado. Pedido {reference} por {_money(total)}.\n\n"
        f"Lamborghini Colección Chile\n"
    )
    return subject, text, html


_STATUS_COPY = {
    "processing": "Tu pedido está en proceso. Estamos preparando tus productos.",
    "confirmed": "Tu pedido fue confirmado. Pronto coordinaremos el envío.",
    "shipped": "Tu pedido fue enviado.",
    "returned": "Registramos la devolución de tu pedido y el reembolso del pago.",
}


def render_status_changed(
    *,
    customer_name: str,
    reference: str,
    status: str,
    total: int,
    storefront_url: str,
    lines: list[dict[str, Any]] | None = None,
) -> tuple[str, str, str]:
    """
    @return: subject, text body, html body
    """
    from app.domain.order_statuses import order_status_label_es

    status_label = order_status_label_es(status, fallback=status)
    subject = f"Pedido {status_label.lower()} · {reference}"
    name = escape(customer_name or "Cliente")
    message = _STATUS_COPY.get((status or "").strip().lower(), f"El estado de tu pedido ahora es {status_label}.")
    items = _rows(list(lines or []))
    items_block = (
        f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:8px 0 18px;">{items}</table>'
        if items
        else ""
    )
    body = f"""
      <p style="margin:0 0 8px;font-size:12px;letter-spacing:0.18em;text-transform:uppercase;color:#c8a96b;">Pedido</p>
      <h1 style="margin:0 0 16px;font-size:26px;line-height:1.2;font-weight:700;">{escape(status_label)}</h1>
      <p style="margin:0 0 18px;font-size:15px;line-height:1.6;color:#333;">
        Hola {name}, {escape(message)} Referencia <strong>{escape(reference)}</strong>.
        Total <strong>{_money(total)}</strong>.
      </p>
      {items_block}
    """
    html = _shell(
        title=subject,
        preheader=f"{status_label}: {reference}.",
        body=body,
        storefront_url=storefront_url,
    )
    text = (
        f"Hola {customer_name},\n\n"
        f"{message}\n"
        f"Pedido {reference}. Total {_money(total)}.\n\n"
        f"Lamborghini Colección Chile\n"
    )
    return subject, text, html


def render_refund_issued(
    *,
    customer_name: str,
    reference: str,
    total: int,
    storefront_url: str,
    via_gateway: bool,
) -> tuple[str, str, str]:
    """
    @return: subject, text body, html body
    """
    subject = f"Reembolso de tu pago · {reference}"
    name = escape(customer_name or "Cliente")
    if via_gateway:
        detail = (
            f"Hola {name}, reembolsamos <strong>{_money(total)}</strong> del pedido "
            f"<strong>{escape(reference)}</strong> por el mismo medio de pago. "
            "Klap devuelve el dinero a tu tarjeta. El plazo lo define el banco emisor."
        )
        plain = (
            f"Reembolsamos {_money(total)} del pedido {reference} por el mismo medio de pago. "
            "Klap devuelve el dinero a tu tarjeta."
        )
    else:
        detail = (
            f"Hola {name}, registramos la devolución del pedido <strong>{escape(reference)}</strong> "
            f"por <strong>{_money(total)}</strong>."
        )
        plain = f"Registramos la devolución del pedido {reference} por {_money(total)}."
    body = f"""
      <p style="margin:0 0 8px;font-size:12px;letter-spacing:0.18em;text-transform:uppercase;color:#c8a96b;">Reembolso</p>
      <h1 style="margin:0 0 16px;font-size:26px;line-height:1.2;font-weight:700;">Devolvimos tu pago</h1>
      <p style="margin:0;font-size:15px;line-height:1.6;color:#333;">{detail}</p>
    """
    html = _shell(
        title=subject,
        preheader=f"Reembolso de {reference}.",
        body=body,
        storefront_url=storefront_url,
    )
    text = f"Hola {customer_name},\n\n{plain}\n\nLamborghini Colección Chile\n"
    return subject, text, html


def render_payment_rejected(
    *,
    customer_name: str,
    reference: str,
    storefront_url: str,
) -> tuple[str, str, str]:
    subject = f"Pago no concretado · {reference}"
    name = escape(customer_name or "Cliente")
    body = f"""
      <p style="margin:0 0 8px;font-size:12px;letter-spacing:0.18em;text-transform:uppercase;color:#c8a96b;">Pago</p>
      <h1 style="margin:0 0 16px;font-size:26px;line-height:1.2;font-weight:700;">No pudimos confirmar el pago</h1>
      <p style="margin:0;font-size:15px;line-height:1.6;color:#333;">
        Hola {name}, el pago del pedido <strong>{escape(reference)}</strong> no se concretó.
        Puedes volver a intentar desde la tienda o contactarnos si necesitas ayuda.
      </p>
    """
    html = _shell(
        title=subject,
        preheader=f"El pago de {reference} no se concretó.",
        body=body,
        storefront_url=storefront_url,
    )
    text = (
        f"Hola {customer_name},\n\n"
        f"El pago del pedido {reference} no se concretó.\n\n"
        f"Lamborghini Colección Chile\n"
    )
    return subject, text, html
