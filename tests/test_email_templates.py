from app.services.email_templates import (
    render_order_received,
    render_payment_confirmed,
    render_payment_rejected,
)


def test_order_received_template_contains_reference_and_total() -> None:
    subject, text, html = render_order_received(
        customer_name="Ana Pérez",
        reference="LB-ABC123",
        lines=[{"name": "Zapatilla", "qty": 1, "unit_price": 99990, "line_total": 99990}],
        subtotal=99990,
        shipping=0,
        tax=0,
        total=99990,
        status="pending",
        storefront_url="https://lamborghinichile.cl",
    )
    assert "LB-ABC123" in subject
    assert "LB-ABC123" in text
    assert "Zapatilla" in html
    assert "$99.990" in html
    assert "Lamborghini" in html


def test_payment_templates_render() -> None:
    _, _, paid_html = render_payment_confirmed(
        customer_name="Ana",
        reference="LB-1",
        total=99990,
        storefront_url="https://lamborghinichile.cl",
    )
    _, _, rejected_html = render_payment_rejected(
        customer_name="Ana",
        reference="LB-1",
        storefront_url="https://lamborghinichile.cl",
    )
    assert "Tu pago ha sido confirmado" in paid_html
    assert "logo-lamborghini.svg" in paid_html
    assert "no se concretó" in rejected_html
