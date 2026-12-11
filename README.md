# ChromaMart POS · Inventory and Billing Desk
**PYTHON HACKATHON · A.Y. 2026-27**

A vibrant, browser-based Point-of-Sale (POS) and Inventory Management application built with **Streamlit**, **SQLite**, **Altair**, and **ReportLab**.

## Implemented Features
1. **Product Master in SQLite (`db.py`)**: Full CRUD for SKUs, barcodes, categories, unit prices, GST slabs (`0%`, `5%`, `12%`, `18%`, `28%`), live stock quantities, and low-stock thresholds.
2. **Billing Desk with Cart & Discounts (`app.py`)**: Interactive cart with quantity controls, percentage (`%`) or flat (`₹`) discounts, live CGST + SGST + Grand Total calculation, customer details, and payment mode tracking (`UPI`, `Cash`, `Card`).
3. **Level-Up Barcode Scanner Box**: Enter-to-add barcode/SKU input designed for USB/Bluetooth barcode scanners (plus one-click demo barcode chips for instant testing).
4. **Sequential Increasing PDF Bills (`pdf_generator.py`)**: Atomic SQLite counter (`invoice_seq`) generating strictly increasing invoice numbers (`INV-2026-0001`, `INV-2026-0002`, ...) with colorful ReportLab GST invoices and Code128 invoice barcodes.
5. **Automatic Stock Deduction & Low Stock Alerts**: Atomic checkout verifies stock, deducts sold quantities, and surfaces Out-of-Stock / Low-Stock items in the sidebar, top alert banner, and dedicated restock list.
6. **Daily Sales Report & Interactive Charts**: Date-range KPIs and colorful Altair charts (Daily Revenue vs. GST, Category Breakdown, Payment Modes, Top Products) with CSV export.
7. **Search Products & Past Bills**: Filter products by name/barcode/SKU/category/stock status and search historical bills by invoice number, customer, phone, item name, or date range with instant PDF re-download.

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

## Run Automated Tests

```bash
python -m unittest discover -s tests -v
```
