"""Custom colorful CSS theme, badges, and KPI card helpers for ChromaMart POS."""

from __future__ import annotations

import html

CATEGORY_COLORS: dict[str, tuple[str, str]] = {
    "Beverages": ("#0284C7", "#E0F2FE"),
    "Snacks": ("#D97706", "#FEF3C7"),
    "Staples": ("#059669", "#D1FAE5"),
    "Personal Care": ("#DB2777", "#FCE7F3"),
    "Dairy": ("#4F46E5", "#E0E7FF"),
    "Stationery": ("#7C3AED", "#EDE9FE"),
    "Electronics": ("#DC2626", "#FEE2E2"),
}


def get_category_badge(category: str) -> str:
    fg, bg = CATEGORY_COLORS.get(category, ("#334155", "#E2E8F0"))
    safe_cat = html.escape(category)
    return (
        f'<span style="display:inline-block;padding:2px 9px;border-radius:999px;'
        f'font-size:0.74rem;font-weight:700;color:{fg};background:{bg};">'
        f'{safe_cat}</span>'
    )


def get_stock_badge(stock: int, threshold: int) -> str:
    if stock <= 0:
        return (
            '<span class="stock-alert" style="display:inline-block;padding:2px 9px;border-radius:999px;'
            'font-size:0.74rem;font-weight:700;color:#B91C1C;background:#FEE2E2;">'
            'OUT OF STOCK</span>'
        )
    if stock <= threshold:
        return (
            f'<span class="stock-alert" style="display:inline-block;padding:2px 9px;border-radius:999px;'
            f'font-size:0.74rem;font-weight:700;color:#B45309;background:#FEF3C7;">'
            f'LOW · {stock} left</span>'
        )
    return (
        f'<span style="display:inline-block;padding:2px 9px;border-radius:999px;'
        f'font-size:0.74rem;font-weight:700;color:#047857;background:#D1FAE5;">'
        f'IN STOCK · {stock}</span>'
    )


def render_kpi_card(title: str, value: str, subtitle: str, gradient: str) -> str:
    return f"""
    <div class="kpi-card" style="
        background: {gradient};
        border-radius: 16px;
        padding: 16px 18px;
        color: #FFFFFF;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.10);
        margin-bottom: 10px;
    ">
        <div style="font-size:0.78rem;font-weight:700;letter-spacing:0.05em;text-transform:uppercase;opacity:0.9;">
            {html.escape(title)}
        </div>
        <div style="font-size:1.65rem;font-weight:800;margin:4px 0 2px 0;line-height:1.15;">
            {html.escape(value)}
        </div>
        <div style="font-size:0.8rem;opacity:0.88;">
            {html.escape(subtitle)}
        </div>
    </div>
    """


GLOBAL_CSS = """
<style>
/* App background subtle rainbow mesh */
[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(circle at 8% 4%, rgba(109, 40, 217, 0.08), transparent 34%),
        radial-gradient(circle at 92% 6%, rgba(244, 63, 94, 0.08), transparent 32%),
        radial-gradient(circle at 50% 95%, rgba(13, 148, 136, 0.07), transparent 40%),
        #F8FAFC;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1E1B4B 0%, #312E81 55%, #4C1D95 100%);
    color: #F8FAFC;
}
[data-testid="stSidebar"] * {
    color: #F8FAFC;
}
[data-testid="stSidebar"] .stButton > button {
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.25);
    color: #FFFFFF;
    border-radius: 10px;
    font-weight: 600;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(255, 255, 255, 0.24);
    border-color: #FDE68A;
}

/* Hero Banner */
.hero-banner {
    background: linear-gradient(120deg, #312E81 0%, #6D28D9 48%, #EC4899 100%);
    border-radius: 20px;
    padding: 20px 26px;
    color: #FFFFFF;
    margin-bottom: 18px;
    box-shadow: 0 12px 28px rgba(79, 70, 229, 0.22);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
}
.hero-title {
    font-size: 1.75rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    margin: 0;
}
.hero-sub {
    font-size: 0.92rem;
    color: #E0E7FF;
    margin: 4px 0 0 0;
}
.hero-pill {
    background: rgba(255, 255, 255, 0.18);
    border: 1px solid rgba(255, 255, 255, 0.30);
    border-radius: 999px;
    padding: 8px 16px;
    font-size: 0.85rem;
    font-weight: 700;
    backdrop-filter: blur(6px);
}

/* Scanner Zone */
.scanner-box {
    background: linear-gradient(135deg, #EEF2FF 0%, #FDF2F8 100%);
    border: 2px dashed #6D28D9;
    border-radius: 16px;
    padding: 14px 16px 8px 16px;
    margin-bottom: 14px;
}

/* Product Card */
.product-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 12px 14px;
    margin-bottom: 8px;
    box-shadow: 0 4px 10px rgba(15, 23, 42, 0.04);
}

/* Cart Panel */
.cart-summary-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-top: 4px solid #6D28D9;
    border-radius: 16px;
    padding: 14px 16px;
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.06);
}

/* Tabs styling */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background: #EEF2FF;
    padding: 6px;
    border-radius: 14px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 10px;
    font-weight: 700;
    padding: 8px 16px;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #4F46E5, #7C3AED) !important;
    color: #FFFFFF !important;
}

/* Primary Buttons */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #4F46E5 0%, #EC4899 100%);
    border: none;
    border-radius: 12px;
    font-weight: 700;
    color: #FFFFFF;
    box-shadow: 0 6px 16px rgba(109, 40, 217, 0.25);
}
.stButton > button[kind="primary"]:hover {
    filter: brightness(1.06);
}

/* Alert Banner */
.low-stock-banner {
    background: linear-gradient(90deg, #FEF3C7 0%, #FEE2E2 100%);
    border-left: 5px solid #F59E0B;
    border-radius: 12px;
    padding: 12px 16px;
    margin-bottom: 14px;
    color: #78350F;
    font-weight: 600;
}
/* ---------- Animations ---------- */
@keyframes riseIn { from {opacity:0; transform:translateY(14px);} to {opacity:1; transform:none;} }
@keyframes popIn { 0% {opacity:0; transform:scale(.92);} 70% {transform:scale(1.03);} 100% {opacity:1; transform:scale(1);} }
@keyframes gradientFlow { 0%,100% {background-position:0% 50%;} 50% {background-position:100% 50%;} }
@keyframes pulseRing { 0% {box-shadow:0 0 0 0 rgba(245,158,11,.55);} 100% {box-shadow:0 0 0 9px rgba(245,158,11,0);} }
@keyframes scanSweep { from {background-position:-40% 0;} to {background-position:140% 0;} }

.hero-banner { background-size:220% 220%; animation: riseIn .6s ease-out, gradientFlow 9s ease-in-out infinite; }
.low-stock-banner { animation: riseIn .5s ease-out, pulseRing 1.4s ease-out .6s 3; }
.scanner-box {
    background: linear-gradient(90deg, transparent 35%, rgba(236,72,153,.35) 50%, transparent 65%) no-repeat,
                linear-gradient(135deg, #EEF2FF, #FDF2F8);
    background-size: 40% 100%, 100% 100%;
    animation: scanSweep 2.4s linear infinite;
}
.kpi-card { animation: popIn .5s ease-out; transition: transform .2s; }
.kpi-card:hover { transform: translateY(-4px); }
.grand-total { animation: popIn .35s ease-out; }
.stock-alert { animation: pulseRing 1.6s ease-out infinite; }
[data-testid="stAlert"], [data-testid="stToast"] { animation: popIn .4s ease-out; }
.stTabs [data-baseweb="tab-panel"] { animation: riseIn .35s ease-out; }
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
    transition: transform .15s, box-shadow .15s, filter .15s;
}
.stButton > button:not(:disabled):hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
    transform: translateY(-2px); box-shadow: 0 8px 18px rgba(109,40,217,.25);
}
.stButton > button:not(:disabled):active, .stFormSubmitButton > button:active { transform: scale(.96); }
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>

"""
