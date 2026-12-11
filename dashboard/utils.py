"""Shared styling, database query helpers, filters, and Indian formatters for FinSight."""

from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from etl.config import DB_PATH

# -----------------------------------------------------------------------------
# Design System Tokens
# -----------------------------------------------------------------------------
NAVY = "#101828"
NAVY_SURFACE = "#1D2939"
SURFACE_BG = "#F8FAFC"
CARD_BG = "#FFFFFF"
BORDER_COLOR = "#E2E8F0"
TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#475569"
TEXT_MUTED = "#64748B"

EMERALD = "#059669"
EMERALD_SOFT = "#ECFDF5"
RED_MUTED = "#DC2626"
RED_SOFT = "#FEF2F2"
BLUE_DIGITAL = "#2563EB"
BLUE_SKY = "#0284C7"
BLUE_SOFT = "#EFF6FF"
AMBER = "#D97706"
SLATE_CASH = "#64748B"

CHANNEL_COLORS = {
    "UPI": "#2563EB",
    "Bank Transfer": "#0284C7",
    "Debit Card": "#0EA5E9",
    "Cash": "#64748B",
}

DPD_COLORS = {
    "0 DPD (Current)": "#059669",
    "1-30 DPD": "#3B82F6",
    "31-60 DPD": "#D97706",
    "61-90 DPD": "#EA580C",
    "90+ DPD (NPA)": "#DC2626",
}


# -----------------------------------------------------------------------------
# Indian Formatting Helpers
# -----------------------------------------------------------------------------
def format_indian_int(val: float | int | None) -> str:
    if val is None or pd.isna(val):
        return "0"
    n = int(round(val))
    neg = n < 0
    s = str(abs(n))
    if len(s) <= 3:
        res = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        res = ",".join(reversed(parts)) + "," + last3
    return f"-{res}" if neg else res


def format_inr_compact(val: float | int | None) -> str:
    if val is None or pd.isna(val):
        return "₹0"
    v = float(val)
    sign = "-" if v < 0 else ""
    av = abs(v)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:,.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:,.2f} L"
    if av >= 1e3:
        return f"{sign}₹{format_indian_int(av)}"
    return f"{sign}₹{av:,.2f}"


def format_inr_full(val: float | int | None) -> str:
    if val is None or pd.isna(val):
        return "₹0.00"
    v = float(val)
    sign = "-" if v < 0 else ""
    av = abs(v)
    whole = int(av)
    frac = f"{av - whole:.2f}"[1:]
    return f"{sign}₹{format_indian_int(whole)}{frac}"


# -----------------------------------------------------------------------------
# Database Access Helpers
# -----------------------------------------------------------------------------
@st.cache_data(ttl=300, show_spinner=False)
def run_query(sql: str, params: tuple[Any, ...] | None = None) -> pd.DataFrame:
    """Execute a read-only SQL query against DuckDB and return a DataFrame."""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        if params:
            return con.execute(sql, list(params)).df()
        return con.execute(sql).df()
    finally:
        con.close()


def get_last_refreshed() -> str:
    if Path(DB_PATH).exists():
        ts = datetime.fromtimestamp(Path(DB_PATH).stat().st_mtime)
        return ts.strftime("%d %b %Y, %I:%M %p")
    return "Not Built"


@st.cache_data(ttl=300, show_spinner=False)
def get_filter_options() -> dict:
    months = run_query("SELECT DISTINCT year_month FROM dim_date ORDER BY year_month")["year_month"].tolist()
    states = run_query("SELECT state_name FROM dim_state ORDER BY state_name")["state_name"].tolist()
    branches = run_query("""
        SELECT b.branch_id, b.branch_name, s.state_name, b.tier
        FROM dim_branch b
        INNER JOIN dim_state s ON b.state_key = s.state_key
        ORDER BY s.state_name, b.branch_name
    """)
    products = run_query("SELECT product_name FROM dim_loan_product ORDER BY product_name")["product_name"].tolist()
    return {
        "months": months,
        "states": states,
        "branches": branches,
        "products": products,
    }


def build_dim_where(
    filters: dict,
    state_alias: str = "s",
    branch_alias: str = "b",
    product_alias: str = "p",
) -> tuple[str, list[Any]]:
    """Build parameterized SQL WHERE clauses for state, branch, and product filters."""
    clauses: list[str] = []
    params: list[Any] = []

    if filters.get("states"):
        ph = ",".join(["?"] * len(filters["states"]))
        clauses.append(f"{state_alias}.state_name IN ({ph})")
        params.extend(filters["states"])

    if filters.get("branches"):
        ph = ",".join(["?"] * len(filters["branches"]))
        clauses.append(f"{branch_alias}.branch_name IN ({ph})")
        params.extend(filters["branches"])

    if filters.get("products"):
        ph = ",".join(["?"] * len(filters["products"]))
        clauses.append(f"{product_alias}.product_name IN ({ph})")
        params.extend(filters["products"])

    sql_fragment = (" AND " + " AND ".join(clauses)) if clauses else ""
    return sql_fragment, params


# -----------------------------------------------------------------------------
# Global CSS & Theme Injection
# -----------------------------------------------------------------------------
def inject_custom_css() -> None:
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {TEXT_PRIMARY};
        }}

        .stApp {{
            background-color: {SURFACE_BG};
        }}

        /* Main block spacing */
        .block-container {{
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1440px;
        }}

        /* Deep Navy Sidebar (#101828) */
        [data-testid="stSidebar"] {{
            background-color: {NAVY};
            border-right: 1px solid #1E293B;
        }}

        [data-testid="stSidebar"] * {{
            color: #E2E8F0;
        }}

        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] label {{
            color: #F8FAFC !important;
        }}

        /* Sidebar navigation items */
        [data-testid="stSidebarNav"] a {{
            border-radius: 6px;
            margin: 2px 8px;
            padding: 6px 10px;
        }}
        [data-testid="stSidebarNav"] a:hover {{
            background-color: {NAVY_SURFACE};
        }}
        [data-testid="stSidebarNav"] a[aria-current="page"] {{
            background-color: #1E3A8A;
            color: #FFFFFF !important;
            font-weight: 600;
        }}

        /* Sidebar input controls */
        [data-testid="stSidebar"] [data-baseweb="select"] > div {{
            background-color: #1D2939 !important;
            border-color: #334155 !important;
            color: #F8FAFC !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="tag"] {{
            background-color: #2563EB !important;
            color: #FFFFFF !important;
        }}

        /* Top Header Bar */
        .fs-topbar {{
            background: {CARD_BG};
            border: 1px solid {BORDER_COLOR};
            border-radius: 8px;
            padding: 14px 20px;
            margin-bottom: 18px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
        }}
        .fs-topbar-title {{
            font-size: 1.25rem;
            font-weight: 700;
            color: {NAVY};
            letter-spacing: -0.02em;
            margin: 0;
        }}
        .fs-topbar-sub {{
            font-size: 0.82rem;
            color: {TEXT_MUTED};
            margin-top: 2px;
        }}
        .fs-pill {{
            display: inline-block;
            background: #F1F5F9;
            color: #334155;
            border: 1px solid #E2E8F0;
            border-radius: 5px;
            padding: 3px 9px;
            font-size: 0.75rem;
            font-weight: 500;
            margin-left: 6px;
        }}

        /* KPI Cards */
        .fs-kpi-card {{
            background: {CARD_BG};
            border: 1px solid {BORDER_COLOR};
            border-radius: 8px;
            padding: 14px 16px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
            height: 100%;
        }}
        .fs-kpi-label {{
            font-size: 0.73rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {TEXT_MUTED};
            margin-bottom: 6px;
        }}
        .fs-kpi-value {{
            font-size: 1.48rem;
            font-weight: 700;
            color: {NAVY};
            letter-spacing: -0.02em;
            line-height: 1.2;
        }}
        .fs-kpi-sub {{
            font-size: 0.76rem;
            margin-top: 6px;
            color: {TEXT_SECONDARY};
        }}
        .fs-badge-pos {{
            color: {EMERALD};
            background: {EMERALD_SOFT};
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.72rem;
        }}
        .fs-badge-neg {{
            color: {RED_MUTED};
            background: {RED_SOFT};
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.72rem;
        }}
        .fs-badge-blue {{
            color: {BLUE_DIGITAL};
            background: {BLUE_SOFT};
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.72rem;
        }}

        /* Section Containers */
        .fs-section-title {{
            font-size: 0.98rem;
            font-weight: 600;
            color: {NAVY};
            margin: 12px 0 8px 0;
            letter-spacing: -0.01em;
        }}

        /* Insight Panel */
        .fs-insight-box {{
            background: {CARD_BG};
            border: 1px solid {BORDER_COLOR};
            border-left: 4px solid {BLUE_DIGITAL};
            border-radius: 8px;
            padding: 16px 20px;
            margin-bottom: 16px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
        }}
        .fs-insight-box h4 {{
            margin: 0 0 8px 0;
            color: {NAVY};
            font-size: 0.95rem;
            font-weight: 700;
        }}
        .fs-insight-box ul {{
            margin: 0;
            padding-left: 18px;
            color: {TEXT_SECONDARY};
            font-size: 0.87rem;
            line-height: 1.55;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, sub_html: str = "") -> None:
    st.markdown(
        f"""
        <div class="fs-kpi-card">
            <div class="fs-kpi-label">{label}</div>
            <div class="fs-kpi-value">{value}</div>
            <div class="fs-kpi-sub">{sub_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_and_filters() -> dict:
    """Render FinSight brand mark and global filters in the deep-navy sidebar."""
    opts = get_filter_options()
    months = opts["months"]

    with st.sidebar:
        st.markdown(
            """
            <div style="padding: 6px 4px 14px 4px; border-bottom: 1px solid #1E293B; margin-bottom: 14px;">
                <div style="display:flex; align-items:center; gap:10px;">
                    <svg width="28" height="28" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <rect width="28" height="28" rx="6" fill="#2563EB"/>
                        <path d="M7 18L11.5 13L15.5 16L21 9.5" stroke="white" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
                        <circle cx="21" cy="9.5" r="2" fill="#10B981"/>
                    </svg>
                    <div>
                        <div style="font-size:1.15rem; font-weight:700; color:#FFFFFF; letter-spacing:-0.02em;">FinSight</div>
                        <div style="font-size:0.68rem; color:#94A3B8; letter-spacing:0.01em;">Financial Inclusion. Measurable Intelligence.</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("### Portfolio Filters")

        preset = st.selectbox(
            "Reporting Period Preset",
            ["Full Window (Jan 2024 – Jun 2026)", "Last 12 Months (Jul 2025 – Jun 2026)", "FY 2025–26 (Apr 2025 – Mar 2026)", "Custom Range"],
            index=0,
            key="period_preset",
        )

        if preset == "Full Window (Jan 2024 – Jun 2026)":
            start_ym, end_ym = months[0], months[-1]
        elif preset == "Last 12 Months (Jul 2025 – Jun 2026)":
            start_ym, end_ym = "2025-07", months[-1]
        elif preset == "FY 2025–26 (Apr 2025 – Mar 2026)":
            start_ym, end_ym = "2025-04", "2026-03"
        else:
            c1, c2 = st.columns(2)
            start_ym = c1.selectbox("From", months, index=0, key="custom_start_ym")
            valid_end = [m for m in months if m >= start_ym]
            end_ym = c2.selectbox("To", valid_end, index=len(valid_end) - 1, key="custom_end_ym")

        selected_states = st.multiselect(
            "State",
            opts["states"],
            default=[],
            placeholder="All 6 States",
            key="filter_states",
        )

        branch_df = opts["branches"]
        if selected_states:
            avail_branches = branch_df[branch_df["state_name"].isin(selected_states)]["branch_name"].tolist()
        else:
            avail_branches = branch_df["branch_name"].tolist()

        selected_branches = st.multiselect(
            "Branch",
            avail_branches,
            default=[],
            placeholder="All Branches",
            key="filter_branches",
        )

        selected_products = st.multiselect(
            "Loan Product",
            opts["products"],
            default=[],
            placeholder="All 5 Products",
            key="filter_products",
        )

        st.markdown("---")
        st.markdown(
            f"""
            <div style="font-size:0.74rem; color:#94A3B8; line-height:1.5;">
                <div><strong style="color:#E2E8F0;">Warehouse:</strong> DuckDB Star Schema</div>
                <div><strong style="color:#E2E8F0;">Last Refreshed:</strong> {get_last_refreshed()}</div>
                
            </div>
            """,
            unsafe_allow_html=True,
        )

    return {
        "start_ym": start_ym,
        "end_ym": end_ym,
        "states": selected_states,
        "branches": selected_branches,
        "products": selected_products,
    }


def render_topbar(
    title: str,
    subtitle: str,
    filters: dict,
    export_df: pd.DataFrame | None = None,
    export_filename: str = "finsight_report.csv",
) -> None:
    """Render unified executive top navigation bar with filter pills, timestamp, and export."""
    state_lbl = ", ".join(filters["states"]) if filters["states"] else "All States"
    branch_lbl = f"{len(filters['branches'])} Branch(es)" if filters["branches"] else "All 24 Branches"
    prod_lbl = f"{len(filters['products'])} Product(s)" if filters["products"] else "All 5 Products"

    col_left, col_right = st.columns([4, 1])
    with col_left:
        st.markdown(
            f"""
            <div class="fs-topbar">
                <div>
                    <div class="fs-topbar-title">{title}</div>
                    <div class="fs-topbar-sub">{subtitle}</div>
                </div>
                <div style="text-align:right;">
                    <span class="fs-pill">{filters['start_ym']} → {filters['end_ym']}</span>
                    <span class="fs-pill">{state_lbl}</span>
                    <span class="fs-pill">{branch_lbl}</span>
                    <span class="fs-pill">{prod_lbl}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_right:
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        if export_df is not None and not export_df.empty:
            st.download_button(
                label="Export Report (CSV)",
                data=export_df.to_csv(index=False).encode("utf-8"),
                file_name=export_filename,
                mime="text/csv",
                width="stretch",
            )


def style_plotly(fig: go.Figure, height: int = 360, y_title: str = "", x_title: str = "") -> go.Figure:
    """Apply unified clean FinSight styling to Plotly charts."""
    fig.update_layout(
        height=height,
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Inter, sans-serif", size=12, color=TEXT_PRIMARY),
        margin=dict(l=14, r=14, t=38, b=14),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=11),
        ),
        hoverlabel=dict(bgcolor=NAVY, font_color="#FFFFFF", font_size=12),
    )
    fig.update_xaxes(
        title_text=x_title,
        showgrid=False,
        linecolor=BORDER_COLOR,
        tickfont=dict(size=11, color=TEXT_SECONDARY),
        title_font=dict(size=11, color=TEXT_SECONDARY),
    )
    fig.update_yaxes(
        title_text=y_title,
        gridcolor="#F1F5F9",
        zerolinecolor=BORDER_COLOR,
        tickfont=dict(size=11, color=TEXT_SECONDARY),
        title_font=dict(size=11, color=TEXT_SECONDARY),
    )
    return fig
