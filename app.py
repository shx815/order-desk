from datetime import date, timedelta
from pathlib import Path
import secrets
import sqlite3

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

import orders


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        DATABASE=Path(app.instance_path) / "orders.sqlite3",
        SECRET_KEY=secrets.token_hex(32),
    )
    app.config.update(config or {})

    def db():
        if "db" not in g:
            g.db = orders.connect(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @app.cli.command("init-db")
    def init_database():
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        orders.init_db(db())
        orders.seed_demo(db())
        print("Database ready.")

    @app.template_global()
    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return session["csrf_token"]

    @app.before_request
    def verify_csrf():
        if request.method == "POST":
            expected = session.get("csrf_token")
            if not expected or not secrets.compare_digest(
                expected.encode(), request.form.get("csrf_token", "").encode()
            ):
                abort(400, "Invalid form token. Reload the page and try again.")

    @app.template_filter("money")
    def money(cents):
        return f"${cents // 100:,}.{cents % 100:02d}"

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error):
        if getattr(error, "sqlite_errorcode", None) in {
            sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED
        }:
            return "Database busy. Please try again.", 503
        raise error

    @app.get("/")
    def inventory():
        products = db().execute("SELECT * FROM products ORDER BY id").fetchall()
        return render_template("inventory.html", products=products)

    @app.route("/orders/new", methods=["GET", "POST"])
    def new_order():
        customers = db().execute("SELECT * FROM customers ORDER BY name").fetchall()
        products = db().execute("SELECT * FROM products ORDER BY id").fetchall()
        error = None
        if request.method == "POST":
            try:
                quantities = {
                    product["id"]: quantity
                    for product in products
                    if (quantity := int(request.form.get(f"qty_{product['id']}") or "0")) != 0
                }
                order_id = orders.create_order(db(), int(request.form.get("customer", "")), quantities)
            except orders.OrderError as exc:
                error = str(exc)
            except ValueError:
                error = "Select a customer and enter whole-number quantities."
            else:
                flash("Order created. Inventory updated.", "success")
                return redirect(url_for("order_detail", order_id=order_id), code=303)
        return render_template("new.html", customers=customers, products=products, error=error), (422 if error else 200)

    @app.get("/orders")
    def order_list():
        customer = request.args.get("customer", "")
        start = request.args.get("start", "")
        end = request.args.get("end", "")
        customers = db().execute("SELECT * FROM customers ORDER BY name").fetchall()
        try:
            customer_id = int(customer) if customer else None
            start_date = date.fromisoformat(start) if start else None
            end_date = date.fromisoformat(end) if end else None
            if start_date and end_date and start_date > end_date:
                raise ValueError
            since = start_date.isoformat() if start_date else None
            until = (end_date + timedelta(days=1)).isoformat() if end_date else None
        except (ValueError, OverflowError):
            return render_template("orders.html", rows=[], customers=customers,
                                   error="Choose a valid customer and date range."), 400
        rows = orders.list_orders(db(), customer_id, since, until)
        return render_template("orders.html", rows=rows, customers=customers)

    @app.get("/orders/<int:order_id>")
    def order_detail(order_id):
        order = db().execute(
            orders.ORDER_COLUMNS + " WHERE o.id = ?", (order_id,)
        ).fetchone()
        if order is None:
            abort(404)
        items = db().execute(
            """SELECT p.sku, p.name, i.quantity, i.unit_price_cents,
                      i.quantity * i.unit_price_cents AS subtotal
               FROM order_items AS i JOIN products AS p ON p.id = i.product_id
               WHERE i.order_id = ? ORDER BY i.product_id""",
            (order_id,),
        ).fetchall()
        return render_template("detail.html", order=order, items=items,
                               total=sum(item["subtotal"] for item in items))

    @app.post("/orders/<int:order_id>/<action>")
    def update_order(order_id, action):
        status = {"ship": "shipped", "cancel": "cancelled"}.get(action)
        if status is None or not db().execute(
            "SELECT 1 FROM orders WHERE id = ?", (order_id,)
        ).fetchone():
            abort(404)
        try:
            orders.change_status(db(), order_id, status)
        except orders.OrderError as exc:
            flash(str(exc), "error")
        else:
            flash(f"Order {status}.", "success")
        return redirect(url_for("order_detail", order_id=order_id), code=303)

    return app
