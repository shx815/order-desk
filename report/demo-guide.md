# Order Desk screencast

Target runtime: 6:05. Show the actual app, code, terminal, and report results. Prepare the inventory and order pages, `orders.py`, and two terminal tabs. A freshly initialized copy gives predictable starting stock.

For a before/after snapshot, run this whenever the narration calls for checking the database.

```sh
sqlite3 -header -column instance/orders.sqlite3 \
  "SELECT sku, stock FROM products WHERE id IN (1,2); SELECT id,status FROM orders ORDER BY id; SELECT order_id,product_id,quantity,unit_price_cents FROM order_items ORDER BY order_id,product_id;"
```

| Time | Screen and narration |
|---|---|
| 0:00–0:45 | Open Inventory and show the architecture diagram. “Order Desk is for staff who need orders and stock to agree. The browser sends form data to Flask. Flask uses a request-local SQLite connection and renders inventory, orders, and their details.” Point out the starting stock and show the first terminal snapshot. |
| 0:45–2:30 | Choose Alex Morgan, enter 2 Desk Mats and 1 Ceramic Mug, and create the order. Show its $61.50 total, inventory 28 and 1, and the committed rows in the terminal. In `orders.py`, show `BEGIN IMMEDIATE`, conditional stock update, item price snapshot, and commit. Explain how Flask redirects to the detail view after the commit. |
| 2:30–3:30 | Enter 1 Desk Mat and 3 Ceramic Mugs for a second order. Show the error and rerun the snapshot. Explain that the first item's update was attempted before the second item failed, and the transaction rolled back both the first stock update and all new order records. |
| 3:30–4:30 | Cancel the first order. Show stock restored to 30 and 2. Explain that the status condition permits restoration only from pending. Create another small order and mark it shipped. |
| 4:30–5:55 | Filter by Alex Morgan and today's UTC date. Open a matching order. Show the SQL and both execution plans in the report or JSON. Explain the shift from scan and sort to index search, report both measured medians, and note that these were warm-cache SQL execution times. |
| 5:55–6:05 | Show the repository README and end on the test summary. |

After upload, open the video link from an account with the same access as the grader and check playback. Supply the video URL to the report generator via `--video-url`.
