from app.domain.entities import Order
from app.repositories.order_repository import InMemoryOrderRepository
from app.services import order_receipt_service
from app.services.order_receipt_service import save_order_receipt


def test_save_order_receipt_links_the_file(tmp_path, monkeypatch):
    monkeypatch.setattr(order_receipt_service, "RECEIPTS_DIR", tmp_path)
    repo = InMemoryOrderRepository(
        seed=[
            Order(
                id=4,
                reference="LB-1",
                created_at="2026-12-07T00:00:00Z",
                customer_name="Ana",
                customer_email="ana@example.com",
                total=1000,
                status="paid",
            )
        ]
    )
    saved = save_order_receipt(repo, 4, "boleta.pdf", b"%PDF-1.4")
    assert saved.has_receipt is True
    assert (tmp_path / "4.pdf").is_file()
