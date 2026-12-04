# Order Desk

A single-store order management application for staff. Browse inventory, create multi-product orders, ship or cancel pending orders, and look up orders by customer and UTC date.

## Start locally

Use Python 3.9 or later and run these commands from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app init-db
python -m flask --app app run
```

Open http://127.0.0.1:5000. The initialization command creates `instance/orders.sqlite3` and inserts missing demo customers and products without overwriting existing stock or orders. This coursework app runs on loopback with fictional data.

## Try the workflow

1. Open Inventory. A fresh database has 30 Desk Mats and 2 Ceramic Mugs.
2. Create an order for Alex Morgan with 2 Desk Mats and 1 Ceramic Mug. The total is $61.50, and available stock becomes 28 and 1.
3. Try another order with 1 Desk Mat and 3 Ceramic Mugs. The app reports insufficient stock. The previous stock counts remain 28 and 1.
4. Cancel the first order and verify stock returns to 30 and 2. Create another order and mark it shipped to exercise the other terminal state.
5. Filter Orders by Alex Morgan and today's UTC date. Open a result to see its saved prices.

## Verify and reproduce

```sh
python -m unittest discover -s tests -v
python benchmark.py
```

The benchmark measures the application’s customer-and-date-range query on 10,000 and 100,000 orders in separate temporary databases. For each size it runs the same statements on the same rows before and after creating the index, performs 8 warmups and times 51 executions per condition, and verifies identical ordered results. See [recorded measurements](evidence/benchmark.json), [test output](evidence/tests.txt), and the [six-minute recording guide](report/demo-guide.md).

| Path | Purpose |
|---|---|
| `app.py`, `templates/`, `static/` | Routes, form handling, views, and styling |
| `orders.py` | Database connections, demo seed data, transactions, and query logic |
| `schema.sql`, `indexes.sql` | Tables, integrity constraints, and index |
| `tests/`, `benchmark.py` | Correctness tests and query evaluation |

## Rebuild the report

Install ReportLab in the environment you use for document generation. Run the report builder after the repository and video links are available, substituting your own details:

```sh
python -m pip install reportlab
python report/build.py --name "Your name" --student-id YOUR_ID --major "Your major" \
  --repo-url "https://github.com/OWNER/REPOSITORY" --video-url "https://YOUR-VIDEO-URL" \
  --output output/pdf/YOUR_ID-report.pdf
```
