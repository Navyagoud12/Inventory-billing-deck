"""ChromaMart POS — Inventory and Billing Desk (Python Hackathon A.Y. 2026-27)."""

from __future__ import annotations

import html
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

import db
from pdf_generator import PDF_OUTPUT_DIR, generate_invoice_pdf
from styles import (
    GLOBAL_CSS,
    get_category_badge,
    get_stock_badge,
    render_kpi_card,
)

st.set_page_config(
    page_title="ChromaMart POS · Inventory & Billing Desk",
    page_icon="🧾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize SQLite database & state
db.init_db()
st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

if "cart" not in st.session_state:
    st.session_state.cart = {}  # {product_id: qty}
if "scan_feedback" not in st.session_state:
    st.session_state.scan_feedback = None
if "last_bill" not in st.session_state:
    st.session_state.last_bill = None


def _add_to_cart(product: dict[str, Any], qty: int = 1) -> tuple[bool, str]:
    pid = int(product["id"])
    available = int(product["stock"])
    if available <= 0:
        return False, f"'{product['name']}' is currently out of stock."
    current_qty = int(st.session_state.cart.get(pid, 0))
    if current_qty + qty > available:
        return False, f"Only {available} {product['unit']} available for '{product['name']}'."
    st.session_state.cart[pid] = current_qty + qty
    return True, f"Added {product['name']} (x{st.session_state.cart[pid]} in cart)."


def _handle_barcode_scan(code: str) -> None:
    cleaned = code.strip()
    if not cleaned:
        st.session_state.scan_feedback = ("warning", "Enter or scan a barcode / SKU first.")
        return
    product = db.find_product_by_code(cleaned)
    if product is None:
        st.session_state.scan_feedback = ("error", f"No product found for barcode/SKU '{cleaned}'.")
        return
    ok, msg = _add_to_cart(product, 1)
    st.session_state.scan_feedback = ("success" if ok else "warning", msg)


def _get_cart_entries() -> list[dict[str, Any]]:
    if not st.session_state.cart:
        return []
    products = {p["id"]: p for p in db.list_products()}
    entries: list[dict[str, Any]] = []
    stale_ids: list[int] = []
    for pid, qty in st.session_state.cart.items():
        prod = products.get(pid)
        if prod is None or prod["stock"] <= 0:
            stale_ids.append(pid)
            continue
        clamped_qty = min(int(qty), int(prod["stock"]))
        st.session_state.cart[pid] = clamped_qty
        entries.append({"product": prod, "qty": clamped_qty})
    for pid in stale_ids:
        st.session_state.cart.pop(pid, None)
    return entries


# ---------------------------------------------------------------------------
# Sidebar: Live Store Snapshot, Low-Stock Watchlist & Quick Stats
# ---------------------------------------------------------------------------
store = db.get_store_settings()
low_stock_items = db.get_low_stock_products()
all_products = db.list_products()
next_inv = db.get_next_invoice_preview()

today_str = date.today().isoformat()
today_report = db.get_daily_sales_report(today_str, today_str)
today_summary = (
    today_report["daily"][0]
    if today_report["daily"]
    else {"gross_revenue": 0.0, "bills_count": 0, "gst_total": 0.0}
)

with st.sidebar:
    st.markdown(f"## 🛍️ {store.get('store_name', 'ChromaMart')}")
    st.caption(store.get("tagline", "Smart POS & Inventory Desk"))
    st.markdown("---")

    st.metric("Next Invoice #", next_inv)
    col_s1, col_s2 = st.columns(2)
    col_s1.metric("Today Sales", f"₹{today_summary['gross_revenue']:,.0f}")
    col_s2.metric("Today Bills", f"{today_summary['bills_count']}")

    st.markdown("---")
    st.markdown(f"### ⚠️ Low Stock Watch ({len(low_stock_items)})")
    if not low_stock_items:
        st.success("All products well stocked!")
    else:
        for item in low_stock_items[:6]:
            badge = "🔴 OUT" if item["stock"] == 0 else f"🟡 {item['stock']} left"
            st.markdown(
                f"<div style='padding:6px 8px;margin-bottom:6px;border-radius:8px;"
                f"background:rgba(255,255,255,0.10);font-size:0.84rem;'>"
                f"<b>{html.escape(item['name'])}</b><br/>"
                f"<span style='opacity:0.85;'>{badge} (Min {item['low_stock_threshold']})</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        if len(low_stock_items) > 6:
            st.caption(f"+ {len(low_stock_items) - 6} more in Product Master")

    st.markdown("---")
    st.caption("PYTHON HACKATHON · A.Y. 2026-27")
    st.caption(f"SQLite DB · {len(all_products)} SKUs loaded")


# ---------------------------------------------------------------------------
# Hero Banner
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="hero-banner">
        <div>
            <div class="hero-title">🌈 {html.escape(store.get('store_name', 'ChromaMart Superette'))} · POS Desk</div>
            <div class="hero-sub">
                {html.escape(store.get('tagline', ''))} &nbsp;|&nbsp;
                GSTIN: {html.escape(store.get('gstin', ''))} &nbsp;|&nbsp;
                Barcode-Ready GST Billing & Live Inventory
            </div>
        </div>
        <div class="hero-pill">🧾 Next Bill: {html.escape(next_inv)} &nbsp;·&nbsp; ⚠️ {len(low_stock_items)} Low Stock</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if low_stock_items:
    out_cnt = sum(1 for i in low_stock_items if i["stock"] == 0)
    low_cnt = len(low_stock_items) - out_cnt
    st.markdown(
        f"""
        <div class="low-stock-banner">
            ⚠️ <b>Inventory Alert:</b> {out_cnt} product(s) out of stock and {low_cnt} product(s) at or below reorder threshold.
            Check the <b>Product Master & Low Stock</b> tab to restock in one click.
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Main Navigation Tabs
# ---------------------------------------------------------------------------
tab_pos, tab_inventory, tab_reports, tab_bills, tab_settings = st.tabs(
    [
        "🧾 Billing Desk (POS)",
        "📦 Product Master & Low Stock",
        "📊 Daily Sales Report",
        "🔎 Past Bills & Search",
        "⚙️ Store Settings",
    ]
)


# ===========================================================================
# TAB 1: BILLING DESK (POS)
# ===========================================================================
with tab_pos:
    pos_left, pos_right = st.columns([1.35, 1.0], gap="large")

    with pos_left:
        # Level-Up Barcode Scanner Box
        st.markdown('<div class="scanner-box">', unsafe_allow_html=True)
        st.markdown("#### 🔫 Barcode Scanner Entry")
        with st.form("barcode_scan_form", clear_on_submit=True):
            b_col1, b_col2 = st.columns([3.2, 1.0])
            scanned_code = b_col1.text_input(
                "Scan or type Barcode / SKU and press Enter",
                placeholder="e.g. 8901058851234 or SKU-101 (USB scanner auto-submits on Enter)",
                label_visibility="collapsed",
            )
            scan_submitted = b_col2.form_submit_button("⚡ Scan / Add", type="primary", width="stretch")
            if scan_submitted:
                _handle_barcode_scan(scanned_code)

        # Quick sample barcode chips for one-click testing
        sample_chips = [p for p in all_products if p["stock"] > 0][:4]
        if sample_chips:
            st.caption("Quick test barcodes (click to simulate scanner):")
            chip_cols = st.columns(len(sample_chips))
            for idx, prod in enumerate(sample_chips):
                if chip_cols[idx].button(
                    f"🏷️ {prod['barcode'][-6:]} · {prod['name'].split()[0]}",
                    key=f"chip_{prod['id']}",
                    width="stretch",
                ):
                    _handle_barcode_scan(prod["barcode"])
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        if st.session_state.scan_feedback:
            level, msg = st.session_state.scan_feedback
            if level == "success":
                st.success(msg)
            elif level == "warning":
                st.warning(msg)
            else:
                st.error(msg)
            st.session_state.scan_feedback = None

        # Product Catalog Search & Quick Add
        st.markdown("#### 🛒 Product Catalog")
        f1, f2 = st.columns([2.2, 1.2])
        pos_search = f1.text_input(
            "Search products",
            placeholder="Search by product name, barcode, SKU, or category...",
            key="pos_search",
            label_visibility="collapsed",
        )
        categories = ["All"] + db.get_categories()
        pos_cat = f2.selectbox("Category", categories, key="pos_cat", label_visibility="collapsed")

        catalog_items = db.list_products(search_query=pos_search, category=pos_cat)
        if not catalog_items:
            st.info("No matching products found. Try clearing your search filter.")
        else:
            for prod in catalog_items:
                p_col1, p_col2, p_col3 = st.columns([2.5, 1.2, 0.9], vertical_alignment="center")
                cat_badge = get_category_badge(prod["category"])
                stk_badge = get_stock_badge(prod["stock"], prod["low_stock_threshold"])
                p_col1.markdown(
                    f"""
                    <div style="padding:4px 0;">
                        <div style="font-weight:700;font-size:0.96rem;color:#0F172A;">
                            {html.escape(prod['name'])}
                        </div>
                        <div style="margin-top:3px;">
                            {cat_badge} &nbsp; {stk_badge}
                            <span style="font-size:0.76rem;color:#64748B;margin-left:6px;">
                                {html.escape(prod['sku'])} · {html.escape(prod['barcode'])}
                            </span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                p_col2.markdown(
                    f"<div style='text-align:right;'>"
                    f"<span style='font-weight:800;font-size:1.0rem;color:#312E81;'>₹{prod['price']:,.2f}</span>"
                    f"<span style='font-size:0.75rem;color:#64748B;'> / {html.escape(prod['unit'])}</span><br/>"
                    f"<span style='font-size:0.75rem;color:#7C3AED;font-weight:600;'>GST {prod['gst_rate']:.0f}%</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                disabled = prod["stock"] <= 0
                if p_col3.button(
                    "➕ Add" if not disabled else "Out",
                    key=f"add_pos_{prod['id']}",
                    disabled=disabled,
                    width="stretch",
                ):
                    ok, msg = _add_to_cart(prod, 1)
                    st.session_state.scan_feedback = ("success" if ok else "warning", msg)
                    st.rerun()
                st.markdown("<hr style='margin:4px 0;border-color:#E2E8F0;opacity:0.6;'>", unsafe_allow_html=True)

    # Right Column: Cart, Discount & PDF Checkout
    with pos_right:
        st.markdown('<div class="cart-summary-card">', unsafe_allow_html=True)
        c_head1, c_head2 = st.columns([2.2, 1.0])
        c_head1.markdown(f"#### 🧾 Active Cart ({sum(st.session_state.cart.values())} items)")
        if st.session_state.cart:
            if c_head2.button("🗑️ Clear", key="clear_cart_btn", width="stretch"):
                st.session_state.cart = {}
                st.rerun()

        cart_entries = _get_cart_entries()
        if not cart_entries:
            st.info("Your cart is empty. Scan a barcode or click **➕ Add** on any product.")
        else:
            for entry in cart_entries:
                prod = entry["product"]
                pid = prod["id"]
                qty = entry["qty"]
                line_base = prod["price"] * qty

                ci1, ci2, ci3, ci4 = st.columns([2.1, 0.55, 0.55, 0.9], vertical_alignment="center")
                ci1.markdown(
                    f"**{html.escape(prod['name'])}**<br/>"
                    f"<span style='font-size:0.76rem;color:#64748B;'>"
                    f"₹{prod['price']:,.2f} × {qty} (+{prod['gst_rate']:.0f}% GST)"
                    f"</span>",
                    unsafe_allow_html=True,
                )
                if ci2.button("➖", key=f"dec_{pid}", width="stretch"):
                    if qty <= 1:
                        st.session_state.cart.pop(pid, None)
                    else:
                        st.session_state.cart[pid] = qty - 1
                    st.rerun()
                if ci3.button("➕", key=f"inc_{pid}", width="stretch", disabled=(qty >= prod["stock"])):
                    st.session_state.cart[pid] = qty + 1
                    st.rerun()
                ci4.markdown(
                    f"<div style='text-align:right;font-weight:700;color:#1E293B;'>₹{line_base:,.2f}</div>",
                    unsafe_allow_html=True,
                )

            st.markdown("---")

            # Discount controls
            d1, d2 = st.columns([1.2, 1.3])
            disc_mode = d1.radio(
                "Discount Type",
                ["Percent (%)", "Flat (₹)"],
                horizontal=True,
                key="disc_mode",
            )
            disc_type_key = "percent" if disc_mode.startswith("Percent") else "flat"
            disc_val = d2.number_input(
                "Discount Value",
                min_value=0.0,
                max_value=100.0 if disc_type_key == "percent" else 100000.0,
                value=0.0,
                step=1.0 if disc_type_key == "percent" else 10.0,
                key="disc_val",
            )

            totals = db.calculate_cart_totals(cart_entries, disc_type_key, disc_val)

            # Customer & Payment inputs
            cu1, cu2 = st.columns(2)
            cust_name = cu1.text_input("Customer Name", value="Walk-in Customer", key="cust_name")
            cust_phone = cu2.text_input("Phone (optional)", placeholder="98765 43210", key="cust_phone")
            pay_mode = st.selectbox("Payment Mode", ["UPI", "Cash", "Card"], key="pay_mode")

            # Live Totals Breakdown
            cgst = round(totals["gst_total"] / 2.0, 2)
            sgst = round(totals["gst_total"] - cgst, 2)
            st.markdown(
                f"""
                <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;padding:12px 14px;margin:10px 0;">
                    <div style="display:flex;justify-content:space-between;font-size:0.9rem;">
                        <span>Subtotal</span><span>₹{totals['subtotal']:,.2f}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:0.9rem;color:#DB2777;">
                        <span>Discount</span><span>- ₹{totals['discount_amount']:,.2f}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:0.86rem;color:#64748B;">
                        <span>Taxable Value</span><span>₹{totals['taxable_amount']:,.2f}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:0.86rem;color:#64748B;">
                        <span>CGST + SGST</span><span>₹{cgst:,.2f} + ₹{sgst:,.2f}</span>
                    </div>
                    <hr style="margin:8px 0;border-color:#CBD5E1;">
                    <div class="grand-total" style="display:flex;justify-content:space-between;font-size:1.25rem;font-weight:800;color:#312E81;">
                        <span>Grand Total</span><span>₹{totals['grand_total']:,.2f}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if st.button("✅ Complete Sale & Generate PDF Bill", type="primary", width="stretch"):
                try:
                    cart_payload = [
                        {"product_id": e["product"]["id"], "qty": e["qty"]}
                        for e in cart_entries
                    ]
                    sale = db.create_sale(
                        cart_items=cart_payload,
                        customer_name=cust_name,
                        customer_phone=cust_phone,
                        payment_mode=pay_mode,
                        discount_type=disc_type_key,
                        discount_value=disc_val,
                    )
                    full_bill = db.get_bill_details(sale["bill_id"])
                    pdf_bytes, saved_pdf = generate_invoice_pdf(full_bill, store, save_to_disk=True)
                    if saved_pdf:
                        db.update_bill_pdf_path(sale["bill_id"], str(saved_pdf))

                    st.session_state.last_bill = {
                        "invoice_no": sale["invoice_no"],
                        "bill_number": sale["bill_number"],
                        "grand_total": sale["grand_total"],
                        "pdf_bytes": pdf_bytes,
                    }
                    st.session_state.cart = {}
                    st.session_state.celebrate = True
                    st.rerun()
                except Exception as exc:
                    st.error(f"Checkout failed: {exc}")

        st.markdown("</div>", unsafe_allow_html=True)

        # Last generated invoice download banner
        if st.session_state.last_bill:
            lb = st.session_state.last_bill
            if st.session_state.pop("celebrate", False):
                st.balloons()
            st.success(
                f"🎉 Bill **{lb['invoice_no']}** (Seq #{lb['bill_number']}) completed for "
                f"**₹{lb['grand_total']:,.2f}**! Stock updated automatically."
            )
            st.download_button(
                label=f"⬇️ Download PDF Bill ({lb['invoice_no']}.pdf)",
                data=lb["pdf_bytes"],
                file_name=f"{lb['invoice_no']}.pdf",
                mime="application/pdf",
                type="primary",
                width="stretch",
            )


# ===========================================================================
# TAB 2: PRODUCT MASTER & LOW STOCK
# ===========================================================================
with tab_inventory:
    st.markdown("### ⚠️ Low Stock & Out-of-Stock Alert List")
    low_items = db.get_low_stock_products()
    if not low_items:
        st.success("All inventory items are safely above their reorder thresholds!")
    else:
        for item in low_items:
            lc1, lc2, lc3, lc4 = st.columns([2.4, 1.1, 1.0, 1.0], vertical_alignment="center")
            lc1.markdown(
                f"**{html.escape(item['name'])}** &nbsp; {get_category_badge(item['category'])}<br/>"
                f"<span style='font-size:0.78rem;color:#64748B;'>SKU: {html.escape(item['sku'])} · Barcode: {html.escape(item['barcode'])}</span>",
                unsafe_allow_html=True,
            )
            lc2.markdown(get_stock_badge(item["stock"], item["low_stock_threshold"]), unsafe_allow_html=True)
            lc3.caption(f"Min Threshold: {item['low_stock_threshold']} {item['unit']}")
            if lc4.button(f"➕ Restock +10", key=f"restock10_{item['id']}", width="stretch"):
                db.restock_product(item["id"], 10)
                st.toast(f"Restocked {item['name']} (+10 {item['unit']})")
                st.rerun()

    st.markdown("---")
    st.markdown("### 📦 Product Master (SQLite)")

    inv_f1, inv_f2, inv_f3 = st.columns([2.0, 1.1, 1.1])
    inv_search = inv_f1.text_input("Search inventory", placeholder="Filter by name, barcode, SKU...", key="inv_search")
    inv_cat = inv_f2.selectbox("Category filter", ["All"] + db.get_categories(), key="inv_cat")
    inv_stk = inv_f3.selectbox("Stock status", ["All", "In Stock", "Low Stock", "Out of Stock"], key="inv_stk")

    filtered_prods = db.list_products(search_query=inv_search, category=inv_cat, stock_filter=inv_stk)
    if filtered_prods:
        df_prods = pd.DataFrame(filtered_prods)[
            ["id", "sku", "barcode", "name", "category", "price", "gst_rate", "stock", "low_stock_threshold", "unit"]
        ]
        df_prods.columns = ["ID", "SKU", "Barcode", "Product Name", "Category", "Price (₹)", "GST %", "Stock", "Min Alert", "Unit"]
        st.dataframe(df_prods, hide_index=True, width="stretch")
    else:
        st.info("No products match the current filters.")

    st.markdown("---")
    crud_left, crud_right = st.columns(2, gap="large")

    with crud_left:
        st.markdown("#### ➕ Add New Product")
        with st.form("add_product_form", clear_on_submit=True):
            a1, a2 = st.columns(2)
            new_sku = a1.text_input("SKU*", placeholder="SKU-113")
            new_barcode = a2.text_input("Barcode*", placeholder="8901234567890")
            new_name = st.text_input("Product Name*", placeholder="e.g. Classic Filter Tea 250g")
            a3, a4, a5 = st.columns(3)
            new_cat = a3.selectbox("Category", ["Beverages", "Snacks", "Staples", "Dairy", "Personal Care", "Stationery", "Electronics"])
            new_price = a4.number_input("Price (₹)*", min_value=0.0, value=100.0, step=5.0)
            new_gst = a5.selectbox("GST %*", [0.0, 5.0, 12.0, 18.0, 28.0], index=2)
            a6, a7, a8 = st.columns(3)
            new_stock = a6.number_input("Opening Stock*", min_value=0, value=20, step=1)
            new_thresh = a7.number_input("Low Stock Alert", min_value=0, value=5, step=1)
            new_unit = a8.text_input("Unit", value="pcs")

            if st.form_submit_button("💾 Save New Product", type="primary", width="stretch"):
                if not new_sku.strip() or not new_barcode.strip() or not new_name.strip():
                    st.error("SKU, Barcode, and Product Name are required.")
                else:
                    try:
                        db.upsert_product(
                            sku=new_sku,
                            barcode=new_barcode,
                            name=new_name,
                            category=new_cat,
                            price=new_price,
                            gst_rate=new_gst,
                            stock=int(new_stock),
                            low_stock_threshold=int(new_thresh),
                            unit=new_unit,
                        )
                        st.success(f"Added '{new_name}' to Product Master!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not save product: {exc}")

    with crud_right:
        st.markdown("#### ✏️ Edit / Restock / Remove Product")
        if not all_products:
            st.info("No products available to edit.")
        else:
            prod_options = {f"{p['name']} ({p['sku']})": p for p in all_products}
            selected_label = st.selectbox("Select product to edit", list(prod_options.keys()), key="edit_select")
            sel_p = prod_options[selected_label]

            with st.form("edit_product_form"):
                e1, e2 = st.columns(2)
                e_sku = e1.text_input("SKU", value=sel_p["sku"])
                e_barcode = e2.text_input("Barcode", value=sel_p["barcode"])
                e_name = st.text_input("Product Name", value=sel_p["name"])
                cat_list = ["Beverages", "Snacks", "Staples", "Dairy", "Personal Care", "Stationery", "Electronics"]
                if sel_p["category"] not in cat_list:
                    cat_list.append(sel_p["category"])
                e3, e4, e5 = st.columns(3)
                e_cat = e3.selectbox("Category", cat_list, index=cat_list.index(sel_p["category"]))
                e_price = e4.number_input("Price (₹)", min_value=0.0, value=float(sel_p["price"]), step=5.0)
                gst_slabs = [0.0, 5.0, 12.0, 18.0, 28.0]
                gst_idx = gst_slabs.index(float(sel_p["gst_rate"])) if float(sel_p["gst_rate"]) in gst_slabs else 2
                e_gst = e5.selectbox("GST %", gst_slabs, index=gst_idx)
                e6, e7, e8 = st.columns(3)
                e_stock = e6.number_input("Stock", min_value=0, value=int(sel_p["stock"]), step=1)
                e_thresh = e7.number_input("Min Alert", min_value=0, value=int(sel_p["low_stock_threshold"]), step=1)
                e_unit = e8.text_input("Unit", value=sel_p["unit"])

                b_upd, b_del = st.columns(2)
                if b_upd.form_submit_button("🔄 Update Product", type="primary", width="stretch"):
                    try:
                        db.upsert_product(
                            sku=e_sku,
                            barcode=e_barcode,
                            name=e_name,
                            category=e_cat,
                            price=e_price,
                            gst_rate=e_gst,
                            stock=int(e_stock),
                            low_stock_threshold=int(e_thresh),
                            unit=e_unit,
                            product_id=sel_p["id"],
                        )
                        st.success(f"Updated '{e_name}'!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Update failed: {exc}")
                if b_del.form_submit_button("🗑️ Delete Product", width="stretch"):
                    db.delete_product(sel_p["id"])
                    st.warning(f"Deleted '{sel_p['name']}'.")
                    st.rerun()


# ===========================================================================
# TAB 3: DAILY SALES REPORT WITH CHARTS
# ===========================================================================
with tab_reports:
    st.markdown("### 📊 Daily Sales & GST Analytics")

    r_col1, r_col2, r_col3 = st.columns([1.2, 1.0, 1.0])
    preset = r_col1.selectbox("Period", ["Last 7 Days", "Today", "Last 30 Days", "Custom Range"], key="rep_preset")
    if preset == "Today":
        rep_start, rep_end = date.today(), date.today()
    elif preset == "Last 7 Days":
        rep_start, rep_end = date.today() - timedelta(days=6), date.today()
    elif preset == "Last 30 Days":
        rep_start, rep_end = date.today() - timedelta(days=29), date.today()
    else:
        rep_start = r_col2.date_input("From Date", value=date.today() - timedelta(days=6), key="rep_start")
        rep_end = r_col3.date_input("To Date", value=date.today(), key="rep_end")

    report = db.get_daily_sales_report(rep_start.isoformat(), rep_end.isoformat())
    daily_df = pd.DataFrame(report["daily"])

    if daily_df.empty:
        st.info("No sales recorded in this date range yet. Complete a sale in the Billing Desk to see charts!")
    else:
        tot_rev = float(daily_df["gross_revenue"].sum())
        tot_net = float(daily_df["net_sales"].sum())
        tot_gst = float(daily_df["gst_total"].sum())
        tot_disc = float(daily_df["discount_total"].sum())
        tot_bills = int(daily_df["bills_count"].sum())
        avg_bill = tot_rev / tot_bills if tot_bills else 0.0

        k1, k2, k3, k4 = st.columns(4)
        k1.markdown(
            render_kpi_card(
                "Gross Revenue",
                f"₹{tot_rev:,.2f}",
                f"{tot_bills} bills · Avg ₹{avg_bill:,.0f}",
                "linear-gradient(135deg, #4F46E5, #7C3AED)",
            ),
            unsafe_allow_html=True,
        )
        k2.markdown(
            render_kpi_card(
                "Net Sales (Excl. GST)",
                f"₹{tot_net:,.2f}",
                "Taxable merchandise value",
                "linear-gradient(135deg, #0D9488, #10B981)",
            ),
            unsafe_allow_html=True,
        )
        k3.markdown(
            render_kpi_card(
                "Total GST Collected",
                f"₹{tot_gst:,.2f}",
                f"CGST ₹{tot_gst/2:,.0f} · SGST ₹{tot_gst/2:,.0f}",
                "linear-gradient(135deg, #EC4899, #F43F5E)",
            ),
            unsafe_allow_html=True,
        )
        k4.markdown(
            render_kpi_card(
                "Discounts Given",
                f"₹{tot_disc:,.2f}",
                f"Across {len(daily_df)} active day(s)",
                "linear-gradient(135deg, #D97706, #F59E0B)",
            ),
            unsafe_allow_html=True,
        )

        # Chart 1: Daily Revenue & GST Chart
        melted = daily_df.melt(
            id_vars=["sale_date", "bills_count"],
            value_vars=["net_sales", "gst_total"],
            var_name="Component",
            value_name="Amount",
        )
        melted["Component"] = melted["Component"].map(
            {"net_sales": "Net Sales (₹)", "gst_total": "GST Collected (₹)"}
        )

        daily_chart = (
            alt.Chart(melted)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
            .encode(
                x=alt.X("sale_date:N", title="Date", axis=alt.Axis(labelAngle=-25)),
                y=alt.Y("Amount:Q", title="Amount (₹)"),
                color=alt.Color(
                    "Component:N",
                    scale=alt.Scale(
                        domain=["Net Sales (₹)", "GST Collected (₹)"],
                        range=["#6D28D9", "#EC4899"],
                    ),
                    legend=alt.Legend(orient="top"),
                ),
                tooltip=[
                    alt.Tooltip("sale_date:N", title="Date"),
                    alt.Tooltip("Component:N", title="Component"),
                    alt.Tooltip("Amount:Q", title="Amount (₹)", format=",.2f"),
                    alt.Tooltip("bills_count:Q", title="Bills"),
                ],
            )
            .properties(height=320, title="Daily Revenue & GST Breakdown")
        )
        st.altair_chart(daily_chart, width="stretch")

        ch1, ch2 = st.columns(2, gap="large")
        with ch1:
            cat_df = pd.DataFrame(report["categories"])
            if not cat_df.empty:
                cat_chart = (
                    alt.Chart(cat_df)
                    .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6)
                    .encode(
                        x=alt.X("revenue:Q", title="Revenue (₹)"),
                        y=alt.Y("category:N", sort="-x", title="Category"),
                        color=alt.Color(
                            "category:N",
                            scale=alt.Scale(scheme="tableau10"),
                            legend=None,
                        ),
                        tooltip=["category", "units_sold", alt.Tooltip("revenue:Q", format=",.2f")],
                    )
                    .properties(height=270, title="Sales by Product Category")
                )
                st.altair_chart(cat_chart, width="stretch")

        with ch2:
            pay_df = pd.DataFrame(report["payments"])
            if not pay_df.empty:
                pay_chart = (
                    alt.Chart(pay_df)
                    .mark_arc(innerRadius=55, outerRadius=105)
                    .encode(
                        theta=alt.Theta("revenue:Q"),
                        color=alt.Color(
                            "payment_mode:N",
                            scale=alt.Scale(
                                domain=["UPI", "Cash", "Card"],
                                range=["#4F46E5", "#10B981", "#F59E0B"],
                            ),
                            legend=alt.Legend(orient="bottom"),
                        ),
                        tooltip=["payment_mode", "bills_count", alt.Tooltip("revenue:Q", format=",.2f")],
                    )
                    .properties(height=270, title="Revenue by Payment Mode")
                )
                st.altair_chart(pay_chart, width="stretch")

        top_df = pd.DataFrame(report["top_products"])
        if not top_df.empty:
            top_chart = (
                alt.Chart(top_df)
                .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6)
                .encode(
                    x=alt.X("revenue:Q", title="Revenue (₹)"),
                    y=alt.Y("product_name:N", sort="-x", title="Top Products"),
                    color=alt.Color("revenue:Q", scale=alt.Scale(scheme="plasma"), legend=None),
                    tooltip=["product_name", "units_sold", alt.Tooltip("revenue:Q", format=",.2f")],
                )
                .properties(height=260, title="Top-Selling Products")
            )
            st.altair_chart(top_chart, width="stretch")

        st.markdown("#### 📋 Daily Summary Table")
        disp_daily = daily_df.rename(
            columns={
                "sale_date": "Date",
                "bills_count": "Bills",
                "subtotal": "Subtotal (₹)",
                "discount_total": "Discounts (₹)",
                "net_sales": "Net Sales (₹)",
                "gst_total": "GST (₹)",
                "gross_revenue": "Gross Revenue (₹)",
            }
        )
        st.dataframe(disp_daily, hide_index=True, width="stretch")
        st.download_button(
            "⬇️ Export Daily Sales CSV",
            data=disp_daily.to_csv(index=False).encode("utf-8"),
            file_name=f"daily_sales_{rep_start}_{rep_end}.csv",
            mime="text/csv",
        )


# ===========================================================================
# TAB 4: PAST BILLS & SEARCH
# ===========================================================================
with tab_bills:
    st.markdown("### 🔎 Search Past Bills & Re-download PDFs")

    b_f1, b_f2, b_f3, b_f4 = st.columns([2.0, 1.0, 1.0, 1.0])
    bill_query = b_f1.text_input(
        "Search bills",
        placeholder="Invoice #, customer name, phone, item name, or barcode...",
        key="bill_search_query",
    )
    bill_start = b_f2.date_input("From", value=date.today() - timedelta(days=30), key="bill_start")
    bill_end = b_f3.date_input("To", value=date.today(), key="bill_end")
    bill_pay = b_f4.selectbox("Payment", ["All", "UPI", "Cash", "Card"], key="bill_pay")

    matching_bills = db.search_bills(
        query=bill_query,
        start_date=bill_start.isoformat(),
        end_date=bill_end.isoformat(),
        payment_mode=bill_pay,
    )

    if not matching_bills:
        st.info("No bills match your search criteria.")
    else:
        bills_df = pd.DataFrame(matching_bills)[
            ["invoice_no", "created_at", "customer_name", "customer_phone", "payment_mode", "discount_amount", "gst_total", "grand_total"]
        ]
        bills_df.columns = ["Invoice No", "Date & Time", "Customer", "Phone", "Payment", "Discount (₹)", "GST (₹)", "Grand Total (₹)"]
        st.dataframe(bills_df, hide_index=True, width="stretch")

        st.markdown("#### 🧾 Inspect Bill & Download PDF")
        bill_map = {
            f"{b['invoice_no']} · {b['customer_name']} · ₹{b['grand_total']:,.2f} ({b['created_at']})": b["id"]
            for b in matching_bills
        }
        selected_bill_label = st.selectbox("Select an invoice", list(bill_map.keys()), key="inspect_bill_sel")
        selected_bill = db.get_bill_details(bill_map[selected_bill_label])

        if selected_bill:
            bd1, bd2 = st.columns([2.2, 1.0])
            with bd1:
                st.markdown(
                    f"**Invoice:** `{selected_bill['invoice_no']}` (Seq #{selected_bill['bill_number']}) &nbsp;|&nbsp; "
                    f"**Customer:** {html.escape(selected_bill['customer_name'])} &nbsp;|&nbsp; "
                    f"**Mode:** {html.escape(selected_bill['payment_mode'])}"
                )
                items_df = pd.DataFrame(selected_bill["items"])[
                    ["product_name", "barcode", "qty", "unit_price", "gst_rate", "line_gst", "line_total"]
                ]
                items_df.columns = ["Item", "Barcode", "Qty", "Rate (₹)", "GST %", "GST (₹)", "Total (₹)"]
                st.dataframe(items_df, hide_index=True, width="stretch")

            with bd2:
                st.metric("Grand Total", f"₹{selected_bill['grand_total']:,.2f}")
                st.caption(
                    f"Subtotal: ₹{selected_bill['subtotal']:,.2f} | "
                    f"Discount: ₹{selected_bill['discount_amount']:,.2f} | "
                    f"GST: ₹{selected_bill['gst_total']:,.2f}"
                )
                pdf_bytes, saved_path = generate_invoice_pdf(selected_bill, store, save_to_disk=True)
                if saved_path:
                    db.update_bill_pdf_path(selected_bill["id"], str(saved_path))
                st.download_button(
                    label=f"⬇️ Download {selected_bill['invoice_no']}.pdf",
                    data=pdf_bytes,
                    file_name=f"{selected_bill['invoice_no']}.pdf",
                    mime="application/pdf",
                    type="primary",
                    width="stretch",
                )


# ===========================================================================
# TAB 5: STORE SETTINGS
# ===========================================================================
with tab_settings:
    st.markdown("### ⚙️ Store Branding & System Info")
    set_c1, set_c2 = st.columns([1.4, 1.0], gap="large")

    with set_c1:
        with st.form("store_settings_form"):
            s_name = st.text_input("Store Name", value=store.get("store_name", ""))
            s_tag = st.text_input("Tagline", value=store.get("tagline", ""))
            s_gstin = st.text_input("GSTIN", value=store.get("gstin", ""))
            s_addr = st.text_input("Address", value=store.get("address", ""))
            s_phone = st.text_input("Phone", value=store.get("phone", ""))
            if st.form_submit_button("💾 Save Store Details", type="primary"):
                db.update_store_settings(s_name, s_tag, s_gstin, s_addr, s_phone)
                st.success("Store settings updated! New and re-downloaded PDF bills will reflect this.")
                st.rerun()

    with set_c2:
        st.info(
            f"**SQLite Database:** `{db.get_db_path()}`\n\n"
            f"**PDF Invoices Folder:** `{PDF_OUTPUT_DIR}`\n\n"
            f"**Next Increasing Bill #:** `{next_inv}`"
        )
        st.markdown("#### 🔄 Reset Demo Database")
        confirm_reset = st.checkbox("Confirm reset all products & bills back to demo seed data")
        if st.button("Reset Demo Data", disabled=not confirm_reset):
            db_file = db.get_db_path()
            if db_file.exists():
                db_file.unlink()
            db.init_db(seed=True)
            st.session_state.cart = {}
            st.session_state.last_bill = None
            st.success("Demo database reset cleanly!")
            st.rerun()
