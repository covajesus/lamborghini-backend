from sqlalchemy import text

from app.db.session import get_session_factory

with get_session_factory()() as session:
    rows = session.execute(
        text("SELECT id, slug FROM products WHERE slug LIKE :q LIMIT 10"),
        {"q": "%escudo%"},
    ).fetchall()
    print(rows)
    rows2 = session.execute(text("SELECT id, slug FROM products LIMIT 5")).fetchall()
    print("sample", rows2)
