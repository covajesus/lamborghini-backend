from app.data.legal_pages_html import PRIVACY_HTML, RETURNS_HTML, SHIPPING_HTML, TERMS_HTML
from app.data.seed import seed_products
from app.domain.entities import (
    Category,
    ContentPage,
    FaqItem,
    InventoryItem,
    Payment,
    ProductGroup,
    ProductLine,
    ProductReview,
    ProductType,
    Role,
    Setting,
    Slide,
    StaffUser,
)
from app.domain.permissions import ALL_PERMISSION_KEYS


def seed_inventory() -> list[InventoryItem]:
    """
    One inventory row per catalog product so storefront purchases can decrement stock.
    """
    overrides = {
        "cap-02": InventoryItem(
            id="inv-1",
            product_id="cap-02",
            sku="LB-H02-01",
            warehouse="Santiago",
            quantity=42,
            reserved=3,
            average_cost=18500,
        ),
        "cap-01": InventoryItem(
            id="inv-2",
            product_id="cap-01",
            sku="LB-H-CREAM",
            warehouse="Santiago",
            quantity=28,
            reserved=1,
            average_cost=21000,
        ),
        "sn-01": InventoryItem(
            id="inv-3",
            product_id="sn-01",
            sku="LB-SN-CREAM",
            warehouse="Viña del Mar",
            quantity=15,
            reserved=2,
            average_cost=42000,
        ),
        "bx-01": InventoryItem(
            id="inv-4",
            product_id="bx-01",
            sku="LB-BX-6PACK",
            warehouse="Santiago",
            quantity=60,
            reserved=8,
            average_cost=12500,
        ),
    }
    items: list[InventoryItem] = []
    for product in seed_products():
        if product.id in overrides:
            items.append(overrides[product.id])
            continue
        items.append(
            InventoryItem(
                id=f"inv-{product.id}",
                product_id=product.id,
                sku=f"LB-{product.id.upper()}",
                warehouse="Santiago",
                quantity=25,
                reserved=0,
                average_cost=0,
            )
        )
    return items


def seed_payments() -> list[Payment]:
    return [
        Payment(
            id="pay-1",
            reference="ORD-10021",
            customer_name="Camila Rojas",
            amount=189000,
            method="Webpay",
            status="paid",
            paid_at="2026-11-02",
        ),
        Payment(
            id="pay-2",
            reference="ORD-10022",
            customer_name="Diego Muñoz",
            amount=99000,
            method="Transferencia",
            status="pending",
            paid_at="2026-11-05",
        ),
        Payment(
            id="pay-3",
            reference="ORD-10023",
            customer_name="Ana Pérez",
            amount=129000,
            method="Webpay",
            status="paid",
            paid_at="2026-11-06",
        ),
    ]


def seed_staff_users() -> list[StaffUser]:
    return [
        StaffUser(id="staff-1", full_name="Store Admin", email="admin@example.com", role="admin", phone="+56 9 1111 1111"),
        StaffUser(id="staff-2", full_name="Valentina Soto", email="valentina@example.com", role="editor", phone="+56 9 2222 2222"),
        StaffUser(id="staff-3", full_name="Mateo Silva", email="mateo@example.com", role="viewer", phone="+56 9 3333 3333", active=False),
    ]


def seed_roles() -> list[Role]:
    editor_permissions = [
        "dashboard.view",
        "products.read",
        "products.write",
        "categories.read",
        "categories.write",
        "slides.read",
        "slides.write",
        "inventory.read",
        "inventory.write",
        "payments.read",
        "payments.write",
    ]
    viewer_permissions = [
        "dashboard.view",
        "products.read",
        "categories.read",
        "slides.read",
        "inventory.read",
        "payments.read",
    ]
    return [
        Role(
            id="role-admin",
            key="admin",
            name="Admin",
            description="Acceso total al administrador: usuarios, roles, catálogo y configuraciones.",
            color="#B8860B",
            permissions=list(ALL_PERMISSION_KEYS),
            is_system=True,
            active=True,
        ),
        Role(
            id="role-editor",
            key="editor",
            name="Editor",
            description="Puede gestionar catálogo, slider, inventario y pagos. Sin acceso a usuarios ni roles.",
            color="#2F5D50",
            permissions=editor_permissions,
            is_system=True,
            active=True,
        ),
        Role(
            id="role-viewer",
            key="viewer",
            name="Viewer",
            description="Solo lectura en catálogo, inventario y pagos. No puede crear ni editar.",
            color="#5B6B7A",
            permissions=viewer_permissions,
            is_system=True,
            active=True,
        ),
    ]


def seed_settings() -> list[Setting]:
    return [
        Setting(id="set-1", key="store_name", label="Nombre de tienda", value="Lamborghini Colección", group="general"),
        Setting(id="set-2", key="currency", label="Moneda", value="CLP", group="general"),
        Setting(id="set-3", key="free_shipping_from", label="Despacho gratis desde", value="250000", group="shipping"),
        Setting(id="set-4", key="support_email", label="Correo soporte", value="soporte@example.com", group="contact"),
        Setting(
            id="set-tax-amount",
            key="tax_percent",
            label="IVA (%)",
            value="0",
            group="tax",
        ),
        Setting(
            id="set-social-instagram",
            key="social_instagram",
            label="Instagram (URL)",
            value="https://www.instagram.com/lamborghini/",
            group="social",
        ),
        Setting(
            id="set-social-facebook",
            key="social_facebook",
            label="Facebook (URL)",
            value="https://www.facebook.com/Lamborghini/",
            group="social",
        ),
        Setting(
            id="set-social-tiktok",
            key="social_tiktok",
            label="TikTok (URL)",
            value="https://www.tiktok.com/@lamborghini",
            group="social",
        ),
        Setting(
            id="set-social-youtube",
            key="social_youtube",
            label="YouTube (URL)",
            value="https://www.youtube.com/user/Lamborghini",
            group="social",
        ),
        Setting(
            id="set-social-x",
            key="social_x",
            label="X / Twitter (URL)",
            value="https://x.com/Lamborghini",
            group="social",
        ),
        Setting(
            id="set-gateway-checkout-flex-enabled",
            key="payment_gateway_checkout_flex_enabled",
            label="Checkout Flex activo",
            value="true",
            group="payment_gateways",
        ),
        Setting(
            id="set-gateway-checkout-flex-sandbox",
            key="payment_gateway_checkout_flex_sandbox",
            label="Checkout Flex sandbox",
            value="true",
            group="payment_gateways",
        ),
    ]


def seed_slides() -> list[Slide]:
    return [
        Slide(
            id="slide-1",
            sort_order=1,
            kicker="Lamborghini",
            title="MISMA\nACTITUD",
            text="Gorras, zapatillas y el escudo en la calle.",
            cta_label="Descubrir",
            cta_to="/shop/accessories",
            image="/media/slider-1.jpg",
            image_position="center center",
        ),
        Slide(
            id="slide-2",
            sort_order=2,
            kicker="Lamborghini",
            title="ITALIAN\nDESIGN",
            text="Premium Caps Collection. Ajuste metálico y malla técnica.",
            cta_label="Descubrir",
            cta_to="/collection/caps",
            image="/media/slider-2.jpg",
            image_position="center 42%",
        ),
        Slide(
            id="slide-3",
            sort_order=3,
            kicker="Lamborghini",
            title="PASO\nFIRME",
            text="Zapatillas coordinadas con cada colorway de gorra.",
            cta_label="Descubrir",
            cta_to="/collection/footwear",
            image="/media/slider-3.jpg",
            image_position="center 40%",
        ),
        Slide(
            id="slide-4",
            sort_order=4,
            kicker="Lamborghini",
            title="SEIS\nLEYENDAS",
            text="Pack 6 boxer trunk. Aventador a Sián.",
            cta_label="Descubrir",
            cta_to="/collection/icons",
            image="/media/slider-4.jpg",
            image_position="65% center",
        ),
    ]


def seed_categories() -> list[Category]:
    return [
        Category(
            id="cat-men",
            slug="men",
            name="Hombre",
            line="Calzado, ropa interior y lifestyle de pista.",
            image="/media/products/prod-sneaker-cream.jpg",
            sort_order=1,
        ),
        Category(
            id="cat-women",
            slug="women",
            name="Mujer",
            line="Zapatillas y gorras de la colección lifestyle.",
            image="/media/products/prod-sneaker-white.jpg",
            sort_order=2,
        ),
        Category(
            id="cat-accessories",
            slug="accessories",
            name="Accesorios",
            line="Gorras premium: Italian Design, ajuste metálico y escudo.",
            image="/media/products/prod-cap-cream.jpg",
            sort_order=3,
        ),
    ]


def seed_content_pages() -> list[ContentPage]:
    return [
        ContentPage(
            id="page-story",
            slug="story",
            name="Historia",
            kicker="La casa",
            title="Lifestyle, no el auto",
            paragraphs=[
                "Lamborghini Colección lleva el ADN de Sant’Agata a la calle: gorras premium, zapatillas coordinadas y el pack Six Icons.",
                "Accesorios es diseño italiano. Calzado acompaña cada colorway. Herencia guarda crema y oliva. Seis Íconos son seis leyendas en un pack.",
                "El escudo va en el parche, en el cierre metálico y en el talón. Driven by passion.",
            ],
            sort_order=1,
        ),
        ContentPage(
            id="page-stores",
            slug="stores",
            name="Tiendas",
            kicker="Salas",
            title="Tiendas",
            paragraphs=[
                "Tres salas en Chile. El stock de tienda y el de la web no siempre coinciden: si buscas una talla justa, escríbenos antes de ir."
            ],
            boutiques=[
                {
                    "city": "Santiago",
                    "place": "Vitacura",
                    "address": "Av. Alonso de Córdova 4120",
                    "hours": "Lun a sáb · 11:00–20:00",
                },
                {
                    "city": "Santiago",
                    "place": "Costanera",
                    "address": "Av. Andrés Bello 2425, nivel 2",
                    "hours": "Todos los días · 11:00–21:00",
                },
                {
                    "city": "Viña del Mar",
                    "place": "Casino",
                    "address": "Av. San Martín 199",
                    "hours": "Lun a sáb · 11:00–20:00",
                },
            ],
            sort_order=2,
        ),
        ContentPage(
            id="page-shipping",
            slug="shipping",
            name="Despachos",
            kicker="Política",
            title="Política de despachos",
            paragraphs=[SHIPPING_HTML],
            sort_order=3,
        ),
        ContentPage(
            id="page-returns",
            slug="returns",
            name="Cambios",
            kicker="Política",
            title="Cambios y devoluciones",
            paragraphs=[RETURNS_HTML],
            sort_order=4,
        ),
        ContentPage(
            id="page-questions",
            slug="questions",
            name="Preguntas",
            kicker="Ayuda",
            title="Preguntas",
            paragraphs=[],
            faqs=[],
            sort_order=5,
        ),
        ContentPage(
            id="page-contact",
            slug="contact",
            name="Contacto",
            kicker="Escribir",
            title="Contacto",
            paragraphs=["Escríbenos por talla, stock de tienda o un pedido. Respondemos en horario de sala."],
            sort_order=6,
        ),
        ContentPage(
            id="page-terms",
            slug="terms",
            name="Términos",
            kicker="Legal",
            title="Términos y condiciones",
            paragraphs=[TERMS_HTML],
            sort_order=7,
        ),
        ContentPage(
            id="page-privacy",
            slug="privacy",
            name="Privacidad",
            kicker="Legal",
            title="Política de privacidad",
            paragraphs=[PRIVACY_HTML],
            sort_order=8,
        ),
    ]


def seed_faqs() -> list[FaqItem]:
    return [
        FaqItem(
            id="faq-envio-llegada",
            topic="Envíos",
            question="¿Cuándo llega el pedido?",
            answer="Lo preparamos en 1 a 2 días hábiles. En la zona central suele llegar entre 2 y 5 días hábiles.",
            sort_order=1,
        ),
        FaqItem(
            id="faq-envio-gratis",
            topic="Envíos",
            question="¿El envío es gratis?",
            answer="Sí, en compras sobre $250.000 a todo Chile. Bajo ese monto el envío es $8.990.",
            sort_order=2,
        ),
        FaqItem(
            id="faq-cambio-talla",
            topic="Cambios",
            question="¿Puedo cambiar la talla?",
            answer="Tienes 30 días, con la prenda sin uso y con etiqueta. En tienda o coordinando el retiro.",
            sort_order=3,
        ),
        FaqItem(
            id="faq-cambio-cuero",
            topic="Cambios",
            question="¿El cuero se cambia?",
            answer="Sí, si no tiene marcas de uso. El cuero no vuelve a stock si ya se usó.",
            sort_order=4,
        ),
        FaqItem(
            id="faq-talla",
            topic="Tallas",
            question="¿Cómo elijo la talla?",
            answer="La sastrería va al cuerpo. Si dudas entre dos, elige la mayor: el cuero no cede como el punto.",
            sort_order=5,
        ),
        FaqItem(
            id="faq-pago",
            topic="Esta web",
            question="¿El pago se cobra?",
            answer="No. Esta vitrina es una demostración. El pedido no se cobra, no se boletea y no se despacha.",
            sort_order=6,
        ),
    ]


def seed_product_reviews() -> list[ProductReview]:
    return [
        ProductReview(
            id="rev-1",
            product_slug="zapatilla-crema-oliva",
            author="Camila R.",
            rating=5,
            title="Muy cómodas",
            body="La crema queda elegante y el ajuste es justo. Llegaron bien embaladas.",
            reviewed_at="2026-09-12",
        ),
        ProductReview(
            id="rev-2",
            product_slug="zapatilla-crema-oliva",
            author="Andrés M.",
            rating=4,
            title="Buen acabado",
            body="Material premium. Pedí media talla más y quedó perfecto.",
            reviewed_at="2026-08-03",
        ),
        ProductReview(
            id="rev-3",
            product_slug="zapatilla-crema-oliva",
            author="Valentina P.",
            rating=5,
            title="Se ven caras",
            body="En persona el cuero y el color oliva se ven mejor que en foto.",
            reviewed_at="2026-07-21",
        ),
        ProductReview(
            id="rev-4",
            product_slug="gorra-shield-negro",
            author="Cliente Lamborghini",
            rating=5,
            title="Calidad de colección",
            body="Buen peso, terminaciones prolijas y el escudo se nota premium.",
            reviewed_at="2026-06-18",
        ),
        ProductReview(
            id="rev-5",
            product_slug="gorra-shield-negro",
            author="Cliente verificado",
            rating=4,
            title="Recomendado",
            body="Cumple con lo prometido. Despacho rápido y empaque cuidado.",
            reviewed_at="2026-05-02",
        ),
    ]


def seed_product_groups() -> list[ProductGroup]:
    return [
        ProductGroup(id="group-cabeza", slug="cabeza", name="Cabeza", sort_order=1),
        ProductGroup(id="group-calzado", slug="calzado", name="Calzado", sort_order=2),
        ProductGroup(id="group-ropa-interior", slug="ropa-interior", name="Ropa interior", sort_order=3),
    ]


def seed_product_types() -> list[ProductType]:
    return [
        ProductType(id="type-gorra", slug="gorra", name="Gorra", sort_order=1),
        ProductType(id="type-zapatillas", slug="zapatillas", name="Zapatillas", sort_order=2),
        ProductType(id="type-boxer", slug="boxer", name="Bóxer", sort_order=3),
    ]


def seed_product_lines() -> list[ProductLine]:
    return [
        ProductLine(id="line-caps", slug="caps", name="Accesorios", sort_order=1),
        ProductLine(id="line-footwear", slug="footwear", name="Calzado", sort_order=2),
        ProductLine(id="line-heritage", slug="heritage", name="Herencia", sort_order=3),
        ProductLine(id="line-icons", slug="icons", name="Seis Íconos", sort_order=4),
    ]
