"""Colorful ReportLab GST PDF invoice generator for ChromaMart POS."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from reportlab.graphics.barcode import code128
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = Path(__file__).resolve().parent
PDF_OUTPUT_DIR = BASE_DIR / "bills_pdf"

# Vibrant ChromaMart palette
INDIGO = colors.HexColor("#312E81")
VIOLET = colors.HexColor("#6D28D9")
CORAL = colors.HexColor("#F43F5E")
TEAL = colors.HexColor("#0D9488")
AMBER = colors.HexColor("#F59E0B")
SLATE_DARK = colors.HexColor("#1E293B")
SLATE_MUTED = colors.HexColor("#64748B")
SURFACE_LIGHT = colors.HexColor("#F8FAFC")
SURFACE_TINT = colors.HexColor("#EEF2FF")
BORDER_COLOR = colors.HexColor("#CBD5E1")


def _fmt_inr(amount: float) -> str:
    return f"Rs. {amount:,.2f}"


def generate_invoice_pdf(
    bill: dict[str, Any],
    store: dict[str, Any],
    output_dir: Path | None = None,
    save_to_disk: bool = True,
) -> tuple[bytes, Path | None]:
    """Render a colorful GST invoice PDF and optionally persist it to disk."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"Invoice {bill['invoice_no']}",
        author=store.get("store_name", "ChromaMart Superette"),
    )

    styles = getSampleStyleSheet()
    store_title_style = ParagraphStyle(
        "StoreTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.white,
        leading=22,
        spaceAfter=2,
    )
    store_sub_style = ParagraphStyle(
        "StoreSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#E0E7FF"),
        leading=12,
    )
    inv_badge_style = ParagraphStyle(
        "InvBadge",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=colors.white,
        alignment=2,
        leading=16,
    )
    inv_meta_style = ParagraphStyle(
        "InvMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=colors.HexColor("#FDE68A"),
        alignment=2,
        leading=12,
    )
    label_style = ParagraphStyle(
        "Label",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=SLATE_MUTED,
        leading=11,
    )
    val_style = ParagraphStyle(
        "Value",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=SLATE_DARK,
        leading=13,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=SLATE_DARK,
        leading=11,
    )
    cell_muted = ParagraphStyle(
        "CellMuted",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        textColor=SLATE_MUTED,
        leading=9.5,
    )

    story: list[Any] = []
    usable_width = A4[0] - 28 * mm

    # 1. Colorful Header Banner
    store_name = store.get("store_name", "ChromaMart Superette")
    tagline = store.get("tagline", "Fresh Finds · Smart Billing Desk")
    gstin = store.get("gstin", "29ABCDE1234F1Z5")
    address = store.get("address", "")
    phone = store.get("phone", "")

    left_header = [
        Paragraph(store_name, store_title_style),
        Paragraph(tagline, store_sub_style),
        Paragraph(f"{address} | Ph: {phone}", store_sub_style),
        Paragraph(f"GSTIN: <b>{gstin}</b>", store_sub_style),
    ]
    right_header = [
        Paragraph("TAX INVOICE", inv_badge_style),
        Paragraph(f"Invoice No: <b>{bill['invoice_no']}</b>", inv_meta_style),
        Paragraph(f"Bill Seq #: {bill['bill_number']}", inv_meta_style),
        Paragraph(f"Date: {bill['created_at']}", inv_meta_style),
    ]

    header_table = Table(
        [[left_header, right_header]],
        colWidths=[usable_width * 0.62, usable_width * 0.38],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), INDIGO),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LINEBELOW", (0, 0), (-1, -1), 3, CORAL),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 5 * mm))

    # 2. Customer & Payment Details Strip
    cust_name = bill.get("customer_name") or "Walk-in Customer"
    cust_phone = bill.get("customer_phone") or "—"
    pay_mode = bill.get("payment_mode") or "UPI"

    meta_table = Table(
        [
            [
                Paragraph("BILLED TO", label_style),
                Paragraph("CONTACT", label_style),
                Paragraph("PAYMENT MODE", label_style),
                Paragraph("INVOICE STATUS", label_style),
            ],
            [
                Paragraph(f"<b>{cust_name}</b>", val_style),
                Paragraph(cust_phone, val_style),
                Paragraph(f"<b>{pay_mode}</b>", val_style),
                Paragraph("<b>PAID</b>", ParagraphStyle("Paid", parent=val_style, textColor=TEAL)),
            ],
        ],
        colWidths=[usable_width * 0.34, usable_width * 0.24, usable_width * 0.22, usable_width * 0.20],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SURFACE_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 1),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 5 * mm))

    # 3. Line Items Table
    col_widths = [
        usable_width * 0.06,  # #
        usable_width * 0.36,  # Item
        usable_width * 0.09,  # Qty
        usable_width * 0.13,  # Rate
        usable_width * 0.10,  # GST %
        usable_width * 0.12,  # GST Amt
        usable_width * 0.14,  # Total
    ]
    rows: list[list[Any]] = [
        ["#", "Item Description", "Qty", "Rate", "GST %", "GST", "Total"]
    ]

    for idx, item in enumerate(bill.get("items", []), start=1):
        item_desc = [
            Paragraph(f"<b>{item['product_name']}</b>", cell_style),
            Paragraph(f"Barcode: {item['barcode']} · {item['category']}", cell_muted),
        ]
        rows.append(
            [
                str(idx),
                item_desc,
                f"{item['qty']} {item.get('unit', 'pcs')}",
                _fmt_inr(float(item["unit_price"])),
                f"{float(item['gst_rate']):.0f}%",
                _fmt_inr(float(item["line_gst"])),
                _fmt_inr(float(item["line_total"])),
            ]
        )

    items_table = Table(rows, colWidths=col_widths, repeatRows=1)
    table_style = [
        ("BACKGROUND", (0, 0), (-1, 0), VIOLET),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    for r in range(1, len(rows)):
        bg = SURFACE_TINT if r % 2 == 0 else colors.white
        table_style.append(("BACKGROUND", (0, r), (-1, r), bg))
    items_table.setStyle(TableStyle(table_style))
    story.append(items_table)
    story.append(Spacer(1, 5 * mm))

    # 4. Barcode + Totals Summary Side-by-Side
    cgst = round(float(bill["gst_total"]) / 2.0, 2)
    sgst = round(float(bill["gst_total"]) - cgst, 2)
    disc_amt = float(bill.get("discount_amount", 0.0))

    summary_rows = [
        ["Subtotal", _fmt_inr(float(bill["subtotal"]))],
    ]
    if disc_amt > 0:
        d_label = (
            f"Discount ({bill['discount_value']:.0f}%)"
            if bill.get("discount_type") == "percent"
            else "Discount (Flat)"
        )
        summary_rows.append([d_label, f"- {_fmt_inr(disc_amt)}"])
    summary_rows.extend(
        [
            ["Taxable Value", _fmt_inr(float(bill["taxable_amount"]))],
            ["CGST", _fmt_inr(cgst)],
            ["SGST", _fmt_inr(sgst)],
            ["Total GST", _fmt_inr(float(bill["gst_total"]))],
            ["GRAND TOTAL", _fmt_inr(float(bill["grand_total"]))],
        ]
    )

    summary_table = Table(
        summary_rows,
        colWidths=[usable_width * 0.24, usable_width * 0.20],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -2), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -2), 9),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("TEXTCOLOR", (0, 0), (-1, -2), SLATE_DARK),
                ("LINEABOVE", (0, -1), (-1, -1), 1.5, INDIGO),
                ("BACKGROUND", (0, -1), (-1, -1), INDIGO),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, -1), (-1, -1), 10.5),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    barcode_box: list[Any] = [
        Paragraph("DIGITAL INVOICE BARCODE", label_style),
        Spacer(1, 2 * mm),
    ]
    try:
        bc = code128.Code128(bill["invoice_no"], barHeight=12 * mm, barWidth=0.95)
        barcode_box.append(bc)
        barcode_box.append(Spacer(1, 1.5 * mm))
    except Exception:
        pass
    barcode_box.append(Paragraph(f"Scan Ref: <b>{bill['invoice_no']}</b>", cell_muted))
    barcode_box.append(Spacer(1, 2 * mm))
    barcode_box.append(
        Paragraph(
            "Thank you for shopping with us! Goods once sold will be exchanged within 7 days with original bill.",
            cell_muted,
        )
    )

    footer_split = Table(
        [[barcode_box, summary_table]],
        colWidths=[usable_width * 0.56, usable_width * 0.44],
    )
    footer_split.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(footer_split)
    story.append(Spacer(1, 6 * mm))
    story.append(HRFlowable(width="100%", thickness=1, color=AMBER))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "Generated by ChromaMart POS · Inventory & Billing Desk (Python Hackathon A.Y. 2026-27)",
            ParagraphStyle("BottomNote", parent=cell_muted, alignment=1),
        )
    )

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    saved_path: Path | None = None
    if save_to_disk:
        target_dir = output_dir or PDF_OUTPUT_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        saved_path = target_dir / f"{bill['invoice_no']}.pdf"
        saved_path.write_bytes(pdf_bytes)

    return pdf_bytes, saved_path
