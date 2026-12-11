"""SQLite database layer for Inventory and Billing Desk (ChromaMart POS)."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "pos_desk.db"


def get_db_path() -> Path:
    env_path = os.environ.get("POS_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None, seed: bool = True) -> None:
    """Create tables if needed and optionally seed realistic sample data."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                barcode TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL CHECK (price >= 0),
                gst_rate REAL NOT NULL CHECK (gst_rate >= 0),
                stock INTEGER NOT NULL CHECK (stock >= 0),
                low_stock_threshold INTEGER NOT NULL DEFAULT 5 CHECK (low_stock_threshold >= 0),
                unit TEXT NOT NULL DEFAULT 'pcs',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS invoice_seq (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                last_number INTEGER NOT NULL DEFAULT 0
            );

            INSERT OR IGNORE INTO invoice_seq (id, last_number) VALUES (1, 0);

            CREATE TABLE IF NOT EXISTS store_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                store_name TEXT NOT NULL,
                tagline TEXT NOT NULL,
                gstin TEXT NOT NULL,
                address TEXT NOT NULL,
                phone TEXT NOT NULL
            );

            INSERT OR IGNORE INTO store_settings (
                id, store_name, tagline, gstin, address, phone
            ) VALUES (
                1,
                'ChromaMart Superette',
                'Fresh Finds · Smart Billing Desk',
                '29ABCDE1234F1Z5',
                '42 Rainbow Arcade, MG Road, Bengaluru - 560001',
                '+91 98765 43210'
            );

            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_number INTEGER NOT NULL UNIQUE,
                invoice_no TEXT NOT NULL UNIQUE,
                customer_name TEXT NOT NULL DEFAULT 'Walk-in Customer',
                customer_phone TEXT NOT NULL DEFAULT '',
                payment_mode TEXT NOT NULL DEFAULT 'UPI',
                subtotal REAL NOT NULL,
                discount_type TEXT NOT NULL DEFAULT 'percent',
                discount_value REAL NOT NULL DEFAULT 0,
                discount_amount REAL NOT NULL DEFAULT 0,
                taxable_amount REAL NOT NULL,
                gst_total REAL NOT NULL,
                grand_total REAL NOT NULL,
                pdf_path TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bill_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id INTEGER NOT NULL,
                product_id INTEGER,
                product_name TEXT NOT NULL,
                barcode TEXT NOT NULL,
                category TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT 'pcs',
                qty INTEGER NOT NULL CHECK (qty > 0),
                unit_price REAL NOT NULL,
                gst_rate REAL NOT NULL,
                line_subtotal REAL NOT NULL,
                line_discount REAL NOT NULL DEFAULT 0,
                line_taxable REAL NOT NULL,
                line_gst REAL NOT NULL,
                line_total REAL NOT NULL,
                FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);
            CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
            CREATE INDEX IF NOT EXISTS idx_bills_created_at ON bills(created_at);
            CREATE INDEX IF NOT EXISTS idx_bills_invoice_no ON bills(invoice_no);
            """
        )

        if seed:
            count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            if count == 0:
                _seed_initial_data(conn)


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    now = datetime.now()
    ts = now.strftime("%Y-%m-%d %H:%M:%S")

    sample_products = [
        ("SKU-101", "8901058851234", "Aroma Filter Coffee 250g", "Beverages", 180.0, 5.0, 24, 6, "pack"),
        ("SKU-102", "8901491101837", "Masala Crunch Chips 90g", "Snacks", 35.0, 12.0, 4, 8, "pack"),
        ("SKU-103", "8901725121112", "Organic Honey Jar 500g", "Staples", 320.0, 5.0, 14, 5, "jar"),
        ("SKU-104", "8901030712345", "Fresh Mint Gel Toothpaste", "Personal Care", 95.0, 18.0, 3, 6, "tube"),
        ("SKU-105", "8902080010221", "Sparkling Berry Soda 300ml", "Beverages", 45.0, 28.0, 32, 10, "can"),
        ("SKU-106", "8904004400119", "Artisan Dark Chocolate 80g", "Snacks", 140.0, 18.0, 18, 5, "bar"),
        ("SKU-107", "8906012340011", "A4 Pastel Notebook 200p", "Stationery", 110.0, 12.0, 2, 5, "pcs"),
        ("SKU-108", "8901262010555", "Farmstead Salted Butter 100g", "Dairy", 58.0, 12.0, 15, 6, "pack"),
        ("SKU-109", "8901063141223", "Almond Oat Milk 1L", "Dairy", 210.0, 12.0, 9, 4, "carton"),
        ("SKU-110", "8901512900442", "USB-C Fast Charge Cable", "Electronics", 299.0, 18.0, 5, 5, "pcs"),
        ("SKU-111", "8901719112233", "Basmati Reserve Rice 1kg", "Staples", 145.0, 5.0, 22, 6, "bag"),
        ("SKU-112", "8901396311008", "Citrus Handwash Refill 750ml", "Personal Care", 165.0, 18.0, 0, 5, "pouch"),
    ]

    conn.executemany(
        """
        INSERT INTO products (
            sku, barcode, name, category, price, gst_rate,
            stock, low_stock_threshold, unit, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [(*item, ts, ts) for item in sample_products],
    )

    product_map = {
        row["sku"]: dict(row)
        for row in conn.execute("SELECT * FROM products").fetchall()
    }

    # Seed 6 days of sample bills (excluding stock deduction since initial stocks above already reflect current shelf stock)
    sample_orders = [
        (5, "10:15:00", "Aarav Mehta", "9845011223", "UPI", "percent", 5.0, [("SKU-101", 2), ("SKU-102", 3)]),
        (4, "14:40:00", "Diya Nair", "9880144556", "Card", "flat", 20.0, [("SKU-103", 1), ("SKU-106", 2)]),
        (3, "17:20:00", "Walk-in Customer", "", "Cash", "percent", 0.0, [("SKU-105", 4), ("SKU-108", 2)]),
        (2, "11:05:00", "Rohan Kulkarni", "9900223344", "UPI", "percent", 10.0, [("SKU-110", 1), ("SKU-107", 2)]),
        (1, "16:30:00", "Sneha Rao", "9741099887", "UPI", "percent", 5.0, [("SKU-109", 2), ("SKU-111", 2)]),
        (0, "09:45:00", "Kabir Sharma", "9811223344", "Cash", "flat", 15.0, [("SKU-101", 1), ("SKU-104", 2), ("SKU-102", 2)]),
        (0, "12:15:00", "Meera Iyer", "9845678901", "UPI", "percent", 5.0, [("SKU-106", 3), ("SKU-105", 2)]),
    ]

    for days_ago, time_str, cust, phone, pay_mode, d_type, d_val, items in sample_orders:
        dt = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d") + f" {time_str}"
        line_inputs = []
        for sku, qty in items:
            p = product_map[sku]
            line_inputs.append({"product": p, "qty": qty})
        totals = calculate_cart_totals(line_inputs, d_type, d_val)
        _insert_bill_record(
            conn=conn,
            customer_name=cust,
            customer_phone=phone,
            payment_mode=pay_mode,
            discount_type=d_type,
            discount_value=d_val,
            totals=totals,
            created_at=dt,
        )


def calculate_cart_totals(
    cart_entries: list[dict[str, Any]],
    discount_type: str = "percent",
    discount_value: float = 0.0,
) -> dict[str, Any]:
    """Compute line-by-line and overall subtotal, discount, GST, and grand total.

    Discount is applied proportionally across line items before computing GST so
    taxable value and GST match Indian GST invoice rules cleanly.
    """
    if not cart_entries:
        return {
            "items": [],
            "subtotal": 0.0,
            "discount_amount": 0.0,
            "taxable_amount": 0.0,
            "gst_total": 0.0,
            "grand_total": 0.0,
        }

    raw_subtotal = sum(float(e["product"]["price"]) * int(e["qty"]) for e in cart_entries)
    raw_subtotal = round(raw_subtotal, 2)

    if discount_type == "percent":
        pct = max(0.0, min(100.0, float(discount_value)))
        discount_amount = round(raw_subtotal * (pct / 100.0), 2)
    else:
        discount_amount = round(max(0.0, min(raw_subtotal, float(discount_value))), 2)

    discount_ratio = (discount_amount / raw_subtotal) if raw_subtotal > 0 else 0.0

    computed_items: list[dict[str, Any]] = []
    running_discount = 0.0
    for idx, entry in enumerate(cart_entries):
        prod = entry["product"]
        qty = int(entry["qty"])
        unit_price = float(prod["price"])
        gst_rate = float(prod["gst_rate"])
        line_sub = round(unit_price * qty, 2)

        if idx == len(cart_entries) - 1:
            line_disc = round(discount_amount - running_discount, 2)
        else:
            line_disc = round(line_sub * discount_ratio, 2)
            running_discount += line_disc

        line_taxable = round(max(0.0, line_sub - line_disc), 2)
        line_gst = round(line_taxable * (gst_rate / 100.0), 2)
        line_total = round(line_taxable + line_gst, 2)

        computed_items.append(
            {
                "product_id": prod["id"],
                "product_name": prod["name"],
                "barcode": prod["barcode"],
                "category": prod["category"],
                "unit": prod.get("unit", "pcs"),
                "qty": qty,
                "unit_price": unit_price,
                "gst_rate": gst_rate,
                "line_subtotal": line_sub,
                "line_discount": line_disc,
                "line_taxable": line_taxable,
                "line_gst": line_gst,
                "line_total": line_total,
            }
        )

    taxable_amount = round(sum(i["line_taxable"] for i in computed_items), 2)
    gst_total = round(sum(i["line_gst"] for i in computed_items), 2)
    grand_total = round(taxable_amount + gst_total, 2)

    return {
        "items": computed_items,
        "subtotal": raw_subtotal,
        "discount_amount": discount_amount,
        "taxable_amount": taxable_amount,
        "gst_total": gst_total,
        "grand_total": grand_total,
    }


def _insert_bill_record(
    conn: sqlite3.Connection,
    customer_name: str,
    customer_phone: str,
    payment_mode: str,
    discount_type: str,
    discount_value: float,
    totals: dict[str, Any],
    created_at: str,
) -> tuple[int, int, str]:
    seq_row = conn.execute("SELECT last_number FROM invoice_seq WHERE id = 1").fetchone()
    next_num = (seq_row["last_number"] if seq_row else 0) + 1
    conn.execute("UPDATE invoice_seq SET last_number = ? WHERE id = 1", (next_num,))

    year = created_at[:4]
    invoice_no = f"INV-{year}-{next_num:04d}"

    cur = conn.execute(
        """
        INSERT INTO bills (
            bill_number, invoice_no, customer_name, customer_phone, payment_mode,
            subtotal, discount_type, discount_value, discount_amount,
            taxable_amount, gst_total, grand_total, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            next_num,
            invoice_no,
            customer_name.strip() or "Walk-in Customer",
            customer_phone.strip(),
            payment_mode,
            totals["subtotal"],
            discount_type,
            float(discount_value),
            totals["discount_amount"],
            totals["taxable_amount"],
            totals["gst_total"],
            totals["grand_total"],
            created_at,
        ),
    )
    bill_id = int(cur.lastrowid)

    conn.executemany(
        """
        INSERT INTO bill_items (
            bill_id, product_id, product_name, barcode, category, unit,
            qty, unit_price, gst_rate, line_subtotal, line_discount,
            line_taxable, line_gst, line_total
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                bill_id,
                item["product_id"],
                item["product_name"],
                item["barcode"],
                item["category"],
                item["unit"],
                item["qty"],
                item["unit_price"],
                item["gst_rate"],
                item["line_subtotal"],
                item["line_discount"],
                item["line_taxable"],
                item["line_gst"],
                item["line_total"],
            )
            for item in totals["items"]
        ],
    )
    return bill_id, next_num, invoice_no


def create_sale(
    cart_items: list[dict[str, int]],
    customer_name: str = "Walk-in Customer",
    customer_phone: str = "",
    payment_mode: str = "UPI",
    discount_type: str = "percent",
    discount_value: float = 0.0,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Atomically verify stock, reduce inventory, and create a numbered bill."""
    if not cart_items:
        raise ValueError("Cart is empty. Add at least one product before checkout.")

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection(db_path) as conn:
        cart_entries: list[dict[str, Any]] = []
        for req in cart_items:
            pid = int(req["product_id"])
            qty = int(req["qty"])
            if qty <= 0:
                raise ValueError("Quantity must be greater than zero.")
            row = conn.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise ValueError(f"Product ID {pid} no longer exists.")
            if row["stock"] < qty:
                raise ValueError(
                    f"Insufficient stock for '{row['name']}': requested {qty}, available {row['stock']}."
                )
            cart_entries.append({"product": dict(row), "qty": qty})

        totals = calculate_cart_totals(cart_entries, discount_type, discount_value)

        for entry in cart_entries:
            conn.execute(
                "UPDATE products SET stock = stock - ?, updated_at = ? WHERE id = ?",
                (entry["qty"], created_at, entry["product"]["id"]),
            )

        bill_id, bill_number, invoice_no = _insert_bill_record(
            conn=conn,
            customer_name=customer_name,
            customer_phone=customer_phone,
            payment_mode=payment_mode,
            discount_type=discount_type,
            discount_value=discount_value,
            totals=totals,
            created_at=created_at,
        )

    return {
        "bill_id": bill_id,
        "bill_number": bill_number,
        "invoice_no": invoice_no,
        "created_at": created_at,
        **totals,
    }


def update_bill_pdf_path(bill_id: int, pdf_path: str, db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute("UPDATE bills SET pdf_path = ? WHERE id = ?", (pdf_path, bill_id))


def get_store_settings(db_path: Path | None = None) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM store_settings WHERE id = 1").fetchone()
        return dict(row) if row else {}


def update_store_settings(
    store_name: str,
    tagline: str,
    gstin: str,
    address: str,
    phone: str,
    db_path: Path | None = None,
) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE store_settings
            SET store_name = ?, tagline = ?, gstin = ?, address = ?, phone = ?
            WHERE id = 1
            """,
            (store_name.strip(), tagline.strip(), gstin.strip(), address.strip(), phone.strip()),
        )


def get_next_invoice_preview(db_path: Path | None = None) -> str:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT last_number FROM invoice_seq WHERE id = 1").fetchone()
        next_num = (row["last_number"] if row else 0) + 1
        return f"INV-{datetime.now().year}-{next_num:04d}"


def list_products(
    search_query: str = "",
    category: str = "All",
    stock_filter: str = "All",
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM products WHERE 1=1"
    params: list[Any] = []

    if search_query.strip():
        like = f"%{search_query.strip()}%"
        sql += " AND (name LIKE ? OR barcode LIKE ? OR sku LIKE ? OR category LIKE ?)"
        params.extend([like, like, like, like])

    if category and category != "All":
        sql += " AND category = ?"
        params.append(category)

    if stock_filter == "Low Stock":
        sql += " AND stock > 0 AND stock <= low_stock_threshold"
    elif stock_filter == "Out of Stock":
        sql += " AND stock = 0"
    elif stock_filter == "In Stock":
        sql += " AND stock > low_stock_threshold"

    sql += " ORDER BY name ASC"
    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_categories(db_path: Path | None = None) -> list[str]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT DISTINCT category FROM products ORDER BY category ASC").fetchall()
        return [r["category"] for r in rows]


def find_product_by_code(code: str, db_path: Path | None = None) -> dict[str, Any] | None:
    cleaned = code.strip()
    if not cleaned:
        return None
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE LOWER(barcode) = LOWER(?) OR LOWER(sku) = LOWER(?)",
            (cleaned, cleaned),
        ).fetchone()
        return dict(row) if row else None


def upsert_product(
    sku: str,
    barcode: str,
    name: str,
    category: str,
    price: float,
    gst_rate: float,
    stock: int,
    low_stock_threshold: int = 5,
    unit: str = "pcs",
    product_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection(db_path) as conn:
        if product_id is None:
            cur = conn.execute(
                """
                INSERT INTO products (
                    sku, barcode, name, category, price, gst_rate,
                    stock, low_stock_threshold, unit, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sku.strip(),
                    barcode.strip(),
                    name.strip(),
                    category.strip(),
                    float(price),
                    float(gst_rate),
                    int(stock),
                    int(low_stock_threshold),
                    unit.strip() or "pcs",
                    now_ts,
                    now_ts,
                ),
            )
            return int(cur.lastrowid)

        conn.execute(
            """
            UPDATE products
            SET sku = ?, barcode = ?, name = ?, category = ?, price = ?,
                gst_rate = ?, stock = ?, low_stock_threshold = ?, unit = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                sku.strip(),
                barcode.strip(),
                name.strip(),
                category.strip(),
                float(price),
                float(gst_rate),
                int(stock),
                int(low_stock_threshold),
                unit.strip() or "pcs",
                now_ts,
                int(product_id),
            ),
        )
        return int(product_id)


def restock_product(product_id: int, add_qty: int, db_path: Path | None = None) -> None:
    if add_qty <= 0:
        raise ValueError("Restock quantity must be positive.")
    now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE products SET stock = stock + ?, updated_at = ? WHERE id = ?",
            (int(add_qty), now_ts, int(product_id)),
        )


def delete_product(product_id: int, db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (int(product_id),))


def get_low_stock_products(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM products
            WHERE stock <= low_stock_threshold
            ORDER BY stock ASC, name ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def search_bills(
    query: str = "",
    start_date: str | None = None,
    end_date: str | None = None,
    payment_mode: str = "All",
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM bills WHERE 1=1"
    params: list[Any] = []

    if query.strip():
        like = f"%{query.strip()}%"
        sql += """
            AND (
                invoice_no LIKE ?
                OR customer_name LIKE ?
                OR customer_phone LIKE ?
                OR CAST(bill_number AS TEXT) LIKE ?
                OR EXISTS (
                    SELECT 1 FROM bill_items bi
                    WHERE bi.bill_id = bills.id
                      AND (bi.product_name LIKE ? OR bi.barcode LIKE ?)
                )
            )
        """
        params.extend([like, like, like, like, like, like])

    if start_date:
        sql += " AND substr(created_at, 1, 10) >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND substr(created_at, 1, 10) <= ?"
        params.append(end_date)
    if payment_mode and payment_mode != "All":
        sql += " AND payment_mode = ?"
        params.append(payment_mode)

    sql += " ORDER BY bill_number DESC"
    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_bill_details(bill_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        bill = conn.execute("SELECT * FROM bills WHERE id = ?", (int(bill_id),)).fetchone()
        if bill is None:
            return None
        items = conn.execute(
            "SELECT * FROM bill_items WHERE bill_id = ? ORDER BY id ASC",
            (int(bill_id),),
        ).fetchall()
        result = dict(bill)
        result["items"] = [dict(i) for i in items]
        return result


def get_daily_sales_report(
    start_date: str,
    end_date: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        daily_rows = conn.execute(
            """
            SELECT
                substr(created_at, 1, 10) AS sale_date,
                COUNT(*) AS bills_count,
                ROUND(SUM(subtotal), 2) AS subtotal,
                ROUND(SUM(discount_amount), 2) AS discount_total,
                ROUND(SUM(taxable_amount), 2) AS net_sales,
                ROUND(SUM(gst_total), 2) AS gst_total,
                ROUND(SUM(grand_total), 2) AS gross_revenue
            FROM bills
            WHERE substr(created_at, 1, 10) >= ? AND substr(created_at, 1, 10) <= ?
            GROUP BY substr(created_at, 1, 10)
            ORDER BY sale_date ASC
            """,
            (start_date, end_date),
        ).fetchall()

        category_rows = conn.execute(
            """
            SELECT
                bi.category AS category,
                SUM(bi.qty) AS units_sold,
                ROUND(SUM(bi.line_total), 2) AS revenue
            FROM bill_items bi
            JOIN bills b ON b.id = bi.bill_id
            WHERE substr(b.created_at, 1, 10) >= ? AND substr(b.created_at, 1, 10) <= ?
            GROUP BY bi.category
            ORDER BY revenue DESC
            """,
            (start_date, end_date),
        ).fetchall()

        top_products = conn.execute(
            """
            SELECT
                bi.product_name AS product_name,
                SUM(bi.qty) AS units_sold,
                ROUND(SUM(bi.line_total), 2) AS revenue
            FROM bill_items bi
            JOIN bills b ON b.id = bi.bill_id
            WHERE substr(b.created_at, 1, 10) >= ? AND substr(b.created_at, 1, 10) <= ?
            GROUP BY bi.product_name
            ORDER BY revenue DESC
            LIMIT 8
            """,
            (start_date, end_date),
        ).fetchall()

        payment_rows = conn.execute(
            """
            SELECT
                payment_mode,
                COUNT(*) AS bills_count,
                ROUND(SUM(grand_total), 2) AS revenue
            FROM bills
            WHERE substr(created_at, 1, 10) >= ? AND substr(created_at, 1, 10) <= ?
            GROUP BY payment_mode
            ORDER BY revenue DESC
            """,
            (start_date, end_date),
        ).fetchall()

        return {
            "daily": [dict(r) for r in daily_rows],
            "categories": [dict(r) for r in category_rows],
            "top_products": [dict(r) for r in top_products],
            "payments": [dict(r) for r in payment_rows],
        }
