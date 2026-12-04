from contextlib import contextmanager
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent

ORDER_COLUMNS = """
    SELECT o.id, o.created_at, o.status, c.name AS customer
    FROM orders AS o JOIN customers AS c ON c.id = o.customer_id
"""
ORDER_SORT = " ORDER BY o.created_at DESC, o.id DESC LIMIT 20"
CUSTOMER_RANGE_QUERY = (
    ORDER_COLUMNS + " WHERE o.customer_id = ? AND o.created_at >= ? AND o.created_at < ?"
    + ORDER_SORT
)


class OrderError(ValueError):
    pass


def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db(db, indexed=True):
    db.executescript((ROOT / "schema.sql").read_text())
    if indexed:
        db.executescript((ROOT / "indexes.sql").read_text())


@contextmanager
def write_transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def seed_demo(db):
    with write_transaction(db):
        db.executemany(
            "INSERT INTO customers(name, email) VALUES (?, ?) ON CONFLICT(email) DO NOTHING",
            [("Alex Morgan", "alex@example.com"), ("Jamie Chen", "jamie@example.com"),
             ("Sam Rivera", "sam@example.com")],
        )
        db.executemany(
            "INSERT INTO products(sku, name, price_cents, stock) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(sku) DO NOTHING",
            [("DESK-01", "Desk Mat", 2400, 30), ("MUG-02", "Ceramic Mug", 1350, 2),
             ("NOTE-03", "Grid Notebook", 850, 48), ("TOTE-04", "Canvas Tote", 1600, 17),
             ("LAMP-05", "Task Lamp", 4900, 0), ("PEN-06", "Gel Pen Set", 650, 25)],
        )


def create_order(db, customer_id, quantities):
    if not quantities:
        raise OrderError("Enter a quantity for at least one product.")
    with write_transaction(db):
        if db.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone() is None:
            raise OrderError("Choose an existing customer.")
        order_id = db.execute(
            "INSERT INTO orders(customer_id) VALUES (?)", (customer_id,)
        ).lastrowid
        for product_id, quantity in quantities.items():
            if not 1 <= quantity <= 999999:
                raise OrderError("Each order quantity must be between 1 and 999,999.")
            product = db.execute(
                "SELECT name, price_cents FROM products WHERE id = ?", (product_id,)
            ).fetchone()
            if product is None:
                raise OrderError("A selected product no longer exists.")
            stock_change = db.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                (quantity, product_id, quantity),
            )
            if stock_change.rowcount != 1:
                raise OrderError(f"Insufficient stock for {product['name']}.")
            db.execute(
                "INSERT INTO order_items VALUES (?, ?, ?, ?)",
                (order_id, product_id, quantity, product["price_cents"]),
            )
    return order_id


def change_status(db, order_id, status):
    if status not in {"shipped", "cancelled"}:
        raise OrderError("Unknown order action.")
    with write_transaction(db):
        result = db.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND status = 'pending'",
            (status, order_id),
        )
        if result.rowcount != 1:
            raise OrderError("Only pending orders can be shipped or cancelled.")
        if status == "cancelled":
            db.execute(
                """UPDATE products SET stock = stock + (
                     SELECT quantity FROM order_items
                     WHERE order_id = ? AND product_id = products.id
                   ) WHERE id IN (SELECT product_id FROM order_items WHERE order_id = ?)""",
                (order_id, order_id),
            )


def list_orders(db, customer_id, since, until):
    if customer_id is not None and since and until:
        return db.execute(CUSTOMER_RANGE_QUERY, (customer_id, since, until)).fetchall()
    clauses = []
    args = []
    for column, op, value in (
        ("o.customer_id", "=", customer_id),
        ("o.created_at", ">=", since),
        ("o.created_at", "<", until),
    ):
        if value is not None:
            clauses.append(f"{column} {op} ?")
            args.append(value)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    return db.execute(ORDER_COLUMNS + where + ORDER_SORT, args).fetchall()
