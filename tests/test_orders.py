import re
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
import unittest

from app import create_app
import orders


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite"
        self.db = orders.connect(self.path)
        self.addCleanup(self.db.close)
        self.app = create_app({"TESTING": True, "DATABASE": self.path})
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.client = self.app.test_client()

    def stock(self):
        return [r[0] for r in self.db.execute("SELECT stock FROM products WHERE id <= 2 ORDER BY id")]

    def form_token(self):
        page = self.client.get("/orders/new")
        match = re.search(r'name="csrf_token" value="([^"]+)"', page.get_data(as_text=True))
        self.assertIsNotNone(match)
        return match[1]

    def submit(self, mug=1):
        return self.client.post("/orders/new", data={
            "csrf_token": self.form_token(), "customer": 1, "qty_1": 2, "qty_2": mug,
        })

    def test_browser_creates_order_and_history_preserves_price(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        response = self.submit()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.stock(), [28, 1])
        self.db.execute("UPDATE products SET price_cents = 9999 WHERE id = 1")
        detail = self.client.get(response.location)
        self.assertIn(b"$61.50", detail.data)
        self.assertIn(b"Desk Mat", detail.data)
        day = self.db.execute("SELECT substr(created_at, 1, 10) FROM orders").fetchone()[0]
        self.assertIn(b"#1", self.client.get(f"/orders?customer=1&start={day}&end={day}").data)
        self.assertIn(b"No matching orders", self.client.get("/orders?customer=2").data)
        self.assertIn(b"No matching orders", self.client.get("/orders?end=2000-01-01").data)
        self.assertEqual(self.client.get("/orders?start=2026-01-01&end=2025-01-01").status_code, 400)

    def test_insufficient_second_item_rolls_back_everything(self):
        response = self.submit(mug=3)
        self.assertEqual(response.status_code, 422)
        self.assertIn(b"Insufficient stock for Ceramic Mug", response.data)
        self.assertEqual(self.stock(), [30, 2])
        for table in ("orders", "order_items"):
            self.assertEqual(self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def test_cancel_restores_inventory_once(self):
        self.submit()
        token = self.form_token()
        self.client.post("/orders/1/cancel", data={"csrf_token": token})
        duplicate = self.client.post("/orders/1/cancel", data={"csrf_token": token}, follow_redirects=True)
        self.assertIn(b"Only pending orders", duplicate.data)
        self.assertEqual(self.stock(), [30, 2])
        self.assertEqual(self.db.execute("SELECT status FROM orders").fetchone()[0], "cancelled")

    def test_shipped_order_cannot_be_cancelled(self):
        self.submit()
        token = self.form_token()
        self.client.post("/orders/1/ship", data={"csrf_token": token})
        response = self.client.post("/orders/1/cancel", data={"csrf_token": token}, follow_redirects=True)
        self.assertIn(b"Only pending orders", response.data)
        self.assertEqual(self.stock(), [28, 1])
        self.assertEqual(self.db.execute("SELECT status FROM orders").fetchone()[0], "shipped")

    def test_parallel_orders_do_not_oversell(self):
        barrier = Barrier(2)

        def place():
            connection = orders.connect(self.path)
            try:
                barrier.wait(timeout=5)
                orders.create_order(connection, 1, {2: 2})
            except orders.OrderError:
                return False
            finally:
                connection.close()
            return True

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(lambda _: place(), range(2))), [False, True])
        self.assertEqual(self.stock(), [30, 0])
        self.assertEqual(self.db.execute("SELECT count(*) FROM orders").fetchone()[0], 1)

    def test_missing_form_token_is_rejected(self):
        self.assertEqual(self.client.post("/orders/new").status_code, 400)


if __name__ == "__main__":
    unittest.main()
