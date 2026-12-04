"""Build the English report from measured results and supplied submission links."""
import argparse
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
INK = colors.HexColor("#17372f")
PALE = colors.HexColor("#e9f1ea")
MUTED = colors.HexColor("#486358")
styles = getSampleStyleSheet()
styles["Normal"].fontSize = 10.5
styles["Normal"].leading = 15
styles["Normal"].spaceAfter = 9
styles["Heading1"].textColor = INK
styles["Heading2"].textColor = INK
styles.add(ParagraphStyle("Caption", fontSize=9, leading=13, textColor=MUTED, spaceAfter=10))
styles.add(ParagraphStyle("SQLBlock", fontName="Courier", fontSize=8.8, leading=12,
                          borderPadding=7, backColor=PALE, spaceAfter=10))


def paragraph(text):
    return Paragraph(text, styles["Normal"])


def heading(text):
    return Paragraph(text, styles["Heading2"])


def caption(text):
    return Paragraph(text, styles["Caption"])


def box(diagram, x, y, w, h, name, lines):
    diagram.add(Rect(x, y, w, h, rx=5, ry=5, strokeColor=MUTED, fillColor=PALE))
    diagram.add(String(x + 10, y + h - 17, name, fontName="Helvetica-Bold",
                       fontSize=11, fillColor=INK))
    for i, line in enumerate(lines):
        diagram.add(String(x + 10, y + h - 32 - 12*i, line,
                           fontName="Helvetica", fontSize=8.5, fillColor=INK))


def architecture():
    diagram = Drawing(485, 102)
    box(diagram, 0, 19, 141, 62, "Browser", ["Inventory, new order, orders", "HTML forms and Jinja views"])
    box(diagram, 172, 19, 141, 62, "Flask / Python", ["Routes and validation", "Order transactions"])
    box(diagram, 344, 19, 141, 62, "SQLite", ["Request-local connection", "Tables, constraints, index"])
    for x in (141, 313):
        diagram.add(Line(x+1, 57, x+29, 57, strokeColor=INK))
        diagram.add(Polygon([x+29, 57, x+24, 60, x+24, 54], fillColor=INK, strokeColor=INK))
        diagram.add(Line(x+1, 40, x+29, 40, strokeColor=INK))
        diagram.add(Polygon([x+1, 40, x+6, 43, x+6, 37], fillColor=INK, strokeColor=INK))
    return diagram


def er_diagram():
    diagram = Drawing(485, 208)
    box(diagram, 0, 106, 183, 89, "customers", ["PK id", "name", "email (UNIQUE)"])
    box(diagram, 302, 106, 183, 89, "orders", ["PK id", "FK customer_id", "created_at, status"])
    box(diagram, 0, 5, 183, 87, "products", ["PK id", "sku (UNIQUE), name", "price_cents, stock"])
    box(diagram, 302, 5, 183, 87, "order_items",
        ["PK/FK order_id", "PK/FK product_id", "quantity, unit_price_cents"])
    for y, label in [(145, "1 to 0..many"), (43, "1 to 0..many")]:
        diagram.add(Line(183, y, 302, y, strokeColor=MUTED))
        diagram.add(String(217, y+5, label, fontSize=8.5, fillColor=INK))
    diagram.add(Line(397, 92, 397, 106, strokeColor=MUTED))
    diagram.add(String(404, 96, "1 to 1..many", fontSize=8, fillColor=INK))
    return diagram


def table(rows, widths):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INK), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def footer(canvas, _doc):
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 9)
    canvas.drawString(49, 33, "Order Desk  /  Course project")
    canvas.drawRightString(A4[0]-49, 33, str(canvas.getPageNumber()))


def link(label, url):
    if not url:
        return f"{label} — pending"
    return f'{label} — <link href="{escape(url, quote=True)}" color="#155c49">{escape(url)}</link>'


def build(args):
    data = json.loads((ROOT / "evidence/benchmark.json").read_text())
    results = [["Orders", "No index (µs)", "With index (µs)", "Ratio", "Identical rows"]]
    for run in data["runs"]:
        baseline = run["baseline"]["median_us"]
        indexed = run["indexed"]["median_us"]
        results.append([f"{run['orders']:,}", f"{baseline:,.2f}", f"{indexed:,.2f}",
                        f"{baseline/indexed:.1f}×", str(len(run["indexed"]["rows"]))])
    p = paragraph
    code = lambda content: Preformatted(content, styles["SQLBlock"])
    title = Paragraph("Order Desk", styles["Title"])
    screenshot = ROOT / "evidence/order-detail.png"
    story = [
        title, caption("TRACK 1  /  DATABASE APPLICATION DEVELOPMENT"),
        heading("1. Group information"),
        p(f"{escape(args.name)} · Student ID {escape(args.student_id)} · "
          f"Undergraduate major: {escape(args.major)}"),
        heading("2. Contribution statement"),
        p("Individual submission. The student selected the problem and approved the scope and "
          "technology stack. Codex assisted with implementation, verification, benchmarking "
          "and preparation of the report and recording guide."),
        heading("3. Project overview"),
        p("Single-store staff need to enter multi-product orders, check stock and track order "
          "status. Updating records separately can leave available stock inconsistent with the "
          "order ledger. Order Desk places stock updates and order changes in the same database "
          "transaction. Staff use it to browse inventory, create orders, ship or cancel pending "
          "orders, and look up past orders by customer and UTC date."),
        heading("4. Technical design"),
        p("The application uses Flask and Jinja for a server-rendered interface, Python's sqlite3 "
          "module for database access, and SQLite for storage. Flask opens a connection on demand "
          "and closes it at request teardown. A successful form POST redirects to the order "
          "detail page after commit. A failed order renders the form with an error after rollback."),
        architecture(), caption("Figure 1. HTTP forms and rendered views connect staff to Flask. Flask sends parameterized SQL to SQLite and receives rows."),
        PageBreak(),
        heading("5. Database design"),
        er_diagram(), caption("Figure 2. ER diagram. An order has at least one line in the application workflow. The composite line key permits one row per product in an order."),
        p("The schema follows third normal form for the modeled dependencies. Customer identity "
          "and current product attributes reside in their own tables. Order date and status "
          "depend on the order key. Quantity and agreed unit price depend on the full order-line "
          "key. The agreed price is a historical fact and may differ between orders for the "
          "same product. Integer cents preserve exact monetary arithmetic. The detail view "
          "calculates the total from the lines."),
        p("Foreign keys are enabled for every application connection. CHECK constraints enforce "
          "valid statuses, nonnegative stock and prices, and positive line quantities. A write "
          "transaction begins with BEGIN IMMEDIATE. Each stock deduction has a quantity guard, "
          "so a failed line causes the header, other lines and stock changes to roll back. "
          "The cancellation update checks for pending status before restoring stock."),
        code("UPDATE products SET stock = stock - ?\nWHERE id = ? AND stock >= ?;"),
        p("The order listing uses an index on (customer_id, created_at). Equality on the leading "
          "column narrows the search to one customer, and the second column bounds the date "
          "range. Results are sorted by timestamp and then by ID to break ties."),
        code(data["sql"].replace(" WHERE", "\nWHERE").replace(" AND", "\n  AND").replace(" ORDER BY", "\nORDER BY").lstrip()),
        PageBreak(),
        heading("6. Evaluation and results"),
        p(f"The benchmark used {escape(data['system'])}, Python {data['python']} and SQLite "
          f"{data['sqlite']}. Using seed {data['seed']}, it generated datasets with {data['customers']} "
          "customers and orders spread across 2025. It selected customer 42 from April 1 through "
          "September 30. Each condition applied ANALYZE, ran 8 warmups and timed 51 query-and-fetch "
          "executions in the same database before and after adding the index."),
        table(results, [68, 97, 108, 69, 108]), Spacer(1, 10),
        caption("Table 1. Median warm-cache query-and-fetch time in microseconds. Ratio is unindexed median divided by indexed median. Raw timings, plans and returned rows are in evidence/benchmark.json."),
        code("Baseline\n  SCAN o\n  USE TEMP B-TREE FOR ORDER BY\nIndexed\n  SEARCH o USING INDEX orders_by_customer_date\n    (customer_id=? AND created_at>? AND created_at<?)"),
        p("Both dataset sizes used the plans shown above. The customer join used its integer "
          "primary key in both cases. The composite index eliminated the observed full order "
          "scan and temporary sort. Both conditions returned identical rows in the same order "
          "at each size. Timings measure this selective query and exclude HTTP and rendering."),
        p("Six automated tests passed. They cover order creation and historical prices, "
          "multi-line rollback, duplicate cancellation, rejection of cancellation after shipping, "
          "simultaneous orders competing for stock, and invalid form tokens. A Chromium walkthrough "
          "also exercised creation, insufficient-stock feedback, cancellation, stock restoration "
          "and a filtered order search."),
        PageBreak(),
    ]
    if screenshot.exists():
        story.extend([Image(str(screenshot), width=440, height=304, hAlign="LEFT"),
                      caption("Figure 3. Actual order detail after a successful two-product purchase.")])
    story.extend([
        heading("7. Challenges and lessons learned"),
        p("The later-line failure test exposed the critical boundary in a multi-product order. "
          "One transaction must contain every stock update and line insert. Protecting the "
          "pending-to-cancelled transition also protects the stock restoration from repeat submissions. "
          "SQLite serializes writers, which keeps this implementation simple for one store and "
          "limits throughput for workloads with frequent concurrent writes. The index evaluation "
          "did not measure write overhead, cold-cache behavior or other filter combinations."),
        heading("8. References"),
        p(link("Pallets, Using SQLite 3 with Flask", "https://flask.palletsprojects.com/en/stable/patterns/sqlite3/")),
        p(link("SQLite, Transaction", "https://sqlite.org/lang_transaction.html")),
        p(link("SQLite, EXPLAIN QUERY PLAN", "https://sqlite.org/eqp.html")),
        heading("9. Links to deliverables"),
        p(link("Source repository", args.repo_url)), p(link("Video demonstration", args.video_url)),
    ])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(args.output), pagesize=A4, title="Order Desk — Course Project",
                            author=args.name, leftMargin=49, rightMargin=49,
                            topMargin=43, bottomMargin=50)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def web_url(value):
    url = urlsplit(value)
    if url.scheme not in {"http", "https"} or not url.netloc:
        raise argparse.ArgumentTypeError("Supply an http or https URL.")
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("name", "student-id", "major"):
        parser.add_argument("--" + label, required=True)
    parser.add_argument("--repo-url", type=web_url)
    parser.add_argument("--video-url", type=web_url)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
