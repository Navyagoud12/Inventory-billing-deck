"""Automated tests for Inventory and Billing Desk (ChromaMart POS)."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

import db
from pdf_generator import generate_invoice_pdf


class TestChromaMartPOS(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_pos.db"
        db.init_db(db_path=self.db_path, seed=False)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_product_master_crud_and_barcode_lookup(self) -> None:
        pid = db.upsert_product(
            sku="SKU-T1",
            barcode="8900000000011",
            name="Test Matcha Latte",
            category="Beverages",
            price=150.0,
            gst_rate=12.0,
            stock=10,
            low_stock_threshold=4,
            unit="can",
            db_path=self.db_path,
        )
        self.assertGreater(pid, 0)

        found = db.find_product_by_code("8900000000011", db_path=self.db_path)
        self.assertIsNotNone(found)
        self.assertEqual(found["name"], "Test Matcha Latte")
        self.assertEqual(found["gst_rate"], 12.0)

        results = db.list_products(search_query="Matcha", db_path=self.db_path)
        self.assertEqual(len(results), 1)

    def test_checkout_reduces_stock_increases_bill_number_and_triggers_low_stock(self) -> None:
        p1 = db.upsert_product(
            sku="SKU-A",
            barcode="1111111111111",
            name="Mango Juice",
            category="Beverages",
            price=100.0,
            gst_rate=12.0,
            stock=6,
            low_stock_threshold=3,
            db_path=self.db_path,
        )

        sale1 = db.create_sale(
            cart_items=[{"product_id": p1, "qty": 4}],
            customer_name="Ananya",
            payment_mode="UPI",
            discount_type="percent",
            discount_value=10.0,
            db_path=self.db_path,
        )
        # 4 * 100 = 400; 10% discount = 40; taxable = 360; 12% GST = 43.20; total = 403.20
        self.assertEqual(sale1["bill_number"], 1)
        self.assertTrue(sale1["invoice_no"].endswith("-0001"))
        self.assertAlmostEqual(sale1["subtotal"], 400.0)
        self.assertAlmostEqual(sale1["discount_amount"], 40.0)
        self.assertAlmostEqual(sale1["gst_total"], 43.20)
        self.assertAlmostEqual(sale1["grand_total"], 403.20)

        # Stock reduced from 6 to 2 (<= threshold 3 -> appears in low stock list)
        low_list = db.get_low_stock_products(db_path=self.db_path)
        self.assertEqual(len(low_list), 1)
        self.assertEqual(low_list[0]["stock"], 2)

        # Oversell protection
        with self.assertRaises(ValueError):
            db.create_sale(
                cart_items=[{"product_id": p1, "qty": 5}],
                db_path=self.db_path,
            )

        # Second valid sale gets strictly increasing bill_number = 2
        sale2 = db.create_sale(
            cart_items=[{"product_id": p1, "qty": 2}],
            discount_type="flat",
            discount_value=20.0,
            db_path=self.db_path,
        )
        self.assertEqual(sale2["bill_number"], 2)
        self.assertTrue(sale2["invoice_no"].endswith("-0002"))

    def test_pdf_generation_and_search_and_daily_report(self) -> None:
        p1 = db.upsert_product(
            sku="SKU-B",
            barcode="2222222222222",
            name="Choco Bar",
            category="Snacks",
            price=50.0,
            gst_rate=18.0,
            stock=20,
            low_stock_threshold=5,
            db_path=self.db_path,
        )
        sale = db.create_sale(
            cart_items=[{"product_id": p1, "qty": 3}],
            customer_name="Vikram",
            customer_phone="9988776655",
            payment_mode="Card",
            db_path=self.db_path,
        )

        bills = db.search_bills(query="Vikram", db_path=self.db_path)
        self.assertEqual(len(bills), 1)
        self.assertEqual(bills[0]["invoice_no"], sale["invoice_no"])

        full_bill = db.get_bill_details(sale["bill_id"], db_path=self.db_path)
        self.assertIsNotNone(full_bill)
        store = db.get_store_settings(db_path=self.db_path)

        pdf_out_dir = Path(self.tmp_dir.name) / "pdfs"
        pdf_bytes, saved_path = generate_invoice_pdf(
            full_bill, store, output_dir=pdf_out_dir, save_to_disk=True
        )
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertIsNotNone(saved_path)
        self.assertTrue(saved_path.exists())

        today_s = date.today().isoformat()
        report = db.get_daily_sales_report(today_s, today_s, db_path=self.db_path)
        self.assertEqual(len(report["daily"]), 1)
        self.assertEqual(report["daily"][0]["bills_count"], 1)


if __name__ == "__main__":
    unittest.main()
