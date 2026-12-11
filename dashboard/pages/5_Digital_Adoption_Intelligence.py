"""Page 5 — Digital Adoption Intelligence (Flagship Differentiating Feature)."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
import streamlit as st

from dashboard.utils import (
    BLUE_DIGITAL,
    CHANNEL_COLORS,
    EMERALD,
    NAVY,
    RED_MUTED,
    SLATE_CASH,
    build_dim_where,
    format_indian_int,
    format_inr_compact,
    render_kpi_card,
    render_topbar,
    run_query,
    style_plotly,
)

filters = st.session_state["active_filters"]
where_sql, dim_params = build_dim_where(filters)

# 1. Monthly Digital Adoption & Growth (MoM / YoY)
monthly_dig = run_query(
    f"""
    WITH m AS (
        SELECT
            d.year_month AS reporting_month,
            COUNT(*) AS total_tx,
            SUM(CASE WHEN fr.is_digital THEN 1 ELSE 0 END) AS digital_tx,
            ROUND(SUM(fr.payment_amount), 2) AS total_val,
            ROUND(SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END), 2) AS digital_val,
            ROUND(SUM(CASE WHEN fr.payment_channel = 'UPI' THEN fr.payment_amount ELSE 0.0 END), 2) AS upi_val,
            ROUND(SUM(CASE WHEN fr.payment_channel = 'Cash' THEN fr.payment_amount ELSE 0.0 END), 2) AS cash_val,
            ROUND(SUM(CASE WHEN fr.payment_channel = 'Bank Transfer' THEN fr.payment_amount ELSE 0.0 END), 2) AS bt_val
        FROM fact_repayment fr
        INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
        INNER JOIN dim_state s ON fr.state_key = s.state_key
        INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
        INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
        WHERE d.year_month BETWEEN ? AND ? {where_sql}
        GROUP BY d.year_month
    )
    SELECT
        *,
        ROUND(100.0 * digital_val / NULLIF(total_val, 0.0), 2) AS digital_val_share_pct,
        ROUND(100.0 * digital_tx / NULLIF(total_tx, 0), 2) AS digital_cnt_share_pct,
        ROUND(100.0 * upi_val / NULLIF(total_val, 0.0), 2) AS upi_share_pct,
        ROUND(100.0 * cash_val / NULLIF(total_val, 0.0), 2) AS cash_share_pct,
        ROUND(100.0 * bt_val / NULLIF(total_val, 0.0), 2) AS bt_share_pct,
        ROUND(
            100.0 * digital_val / NULLIF(total_val, 0.0)
            - LAG(100.0 * digital_val / NULLIF(total_val, 0.0), 1) OVER (ORDER BY reporting_month),
            2
        ) AS mom_pp,
        ROUND(
            100.0 * digital_val / NULLIF(total_val, 0.0)
            - LAG(100.0 * digital_val / NULLIF(total_val, 0.0), 12) OVER (ORDER BY reporting_month),
            2
        ) AS yoy_pp
    FROM m
    ORDER BY reporting_month
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

# 2. Question A: State UPI Adoption & Monthly Trends
state_upi_trend = run_query(
    f"""
    SELECT
        d.year_month AS reporting_month,
        s.state_name,
        ROUND(100.0 * SUM(CASE WHEN fr.payment_channel = 'UPI' THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS upi_share_pct
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY d.year_month, s.state_name
    ORDER BY d.year_month, s.state_name
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

state_upi_rank = run_query(
    f"""
    SELECT
        s.state_name,
        ROUND(SUM(CASE WHEN fr.payment_channel = 'UPI' THEN fr.payment_amount ELSE 0.0 END) / 1e7, 2) AS upi_cr,
        ROUND(100.0 * SUM(CASE WHEN fr.payment_channel = 'UPI' THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS upi_share_pct,
        ROUND(100.0 * SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS digital_share_pct
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY s.state_name
    ORDER BY upi_share_pct DESC
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

# Compute start-to-end UPI growth (pp) per state
if not state_upi_trend.empty:
    first_m = state_upi_trend["reporting_month"].min()
    last_m = state_upi_trend["reporting_month"].max()
    s_first = state_upi_trend[state_upi_trend["reporting_month"] == first_m].set_index("state_name")["upi_share_pct"]
    s_last = state_upi_trend[state_upi_trend["reporting_month"] == last_m].set_index("state_name")["upi_share_pct"]
    state_upi_rank["upi_growth_pp"] = state_upi_rank["state_name"].map(lambda st_n: round(float(s_last.get(st_n, 0) - s_first.get(st_n, 0)), 2))
else:
    state_upi_rank["upi_growth_pp"] = 0.0

# 3. Question B: Product Digital Adoption
prod_dig = run_query(
    f"""
    SELECT
        p.product_name,
        COUNT(*) AS total_tx,
        ROUND(SUM(fr.payment_amount) / 1e7, 2) AS total_cr,
        ROUND(100.0 * SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS digital_val_pct,
        ROUND(100.0 * SUM(CASE WHEN fr.is_digital THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS digital_cnt_pct,
        ROUND(100.0 * SUM(CASE WHEN fr.payment_channel = 'UPI' THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS upi_pct,
        ROUND(100.0 * SUM(CASE WHEN fr.payment_channel = 'Bank Transfer' THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS bt_pct,
        ROUND(100.0 * SUM(CASE WHEN fr.payment_channel = 'Debit Card' THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS dc_pct,
        ROUND(100.0 * SUM(CASE WHEN fr.payment_channel = 'Cash' THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS cash_pct
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY p.product_name
    ORDER BY digital_val_pct DESC
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

# 4. Question C & D: Branch Digital Adoption vs Collection Efficiency & Cash Dependency
branch_intel = run_query(
    f"""
    WITH br_rep AS (
        SELECT
            b.branch_key,
            b.branch_id,
            b.branch_name,
            s.state_name,
            b.tier,
            ROUND(SUM(fr.payment_amount) / 1e7, 2) AS coll_cr,
            ROUND(SUM(CASE WHEN NOT fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / 1e7, 2) AS cash_cr,
            ROUND(100.0 * SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS digital_share_pct,
            ROUND(100.0 * SUM(CASE WHEN NOT fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 2) AS cash_share_pct
        FROM fact_repayment fr
        INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
        INNER JOIN dim_state s ON fr.state_key = s.state_key
        INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
        INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
        WHERE d.year_month BETWEEN ? AND ? {where_sql}
        GROUP BY b.branch_key, b.branch_id, b.branch_name, s.state_name, b.tier
    ),
    br_ce AS (
        SELECT
            sn.branch_key,
            ROUND(100.0 * SUM(sn.collections_in_month) / NULLIF(SUM(sn.scheduled_due_in_month), 0.0), 2) AS collection_efficiency_pct
        FROM fact_loan_monthly_snapshot sn
        INNER JOIN dim_state s ON sn.state_key = s.state_key
        INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
        INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
        WHERE sn.reporting_month BETWEEN ? AND ? {where_sql}
        GROUP BY sn.branch_key
    )
    SELECT
        r.*,
        c.collection_efficiency_pct
    FROM br_rep r
    INNER JOIN br_ce c ON r.branch_key = c.branch_key
    ORDER BY r.cash_share_pct DESC
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params, filters["start_ym"], filters["end_ym"], *dim_params]),
)

branch_hm = run_query(
    f"""
    SELECT
        b.branch_name,
        d.year || '-Q' || d.quarter AS yq,
        ROUND(100.0 * SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / NULLIF(SUM(fr.payment_amount), 0.0), 1) AS digital_pct
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY b.branch_name, yq
    ORDER BY b.branch_name, yq
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

render_topbar(
    "Digital Adoption Intelligence",
    "UPI velocity, product-level digital mix, branch cash dependency, and collection efficiency correlation",
    filters,
    export_df=branch_intel,
    export_filename="finsight_digital_adoption_intelligence.csv",
)

# KPI Strip
tot_val = float(monthly_dig["total_val"].sum()) if not monthly_dig.empty else 0.0
dig_val = float(monthly_dig["digital_val"].sum()) if not monthly_dig.empty else 0.0
tot_tx = int(monthly_dig["total_tx"].sum()) if not monthly_dig.empty else 0
dig_tx = int(monthly_dig["digital_tx"].sum()) if not monthly_dig.empty else 0
upi_val = float(monthly_dig["upi_val"].sum()) if not monthly_dig.empty else 0.0
cash_val = float(monthly_dig["cash_val"].sum()) if not monthly_dig.empty else 0.0

dig_val_pct = (dig_val / tot_val * 100.0) if tot_val > 0 else 0.0
dig_cnt_pct = (dig_tx / tot_tx * 100.0) if tot_tx > 0 else 0.0
upi_pct = (upi_val / tot_val * 100.0) if tot_val > 0 else 0.0
cash_pct = (cash_val / tot_val * 100.0) if tot_val > 0 else 0.0
latest_mom = float(monthly_dig.iloc[-1]["mom_pp"]) if len(monthly_dig) >= 2 and pd.notna(monthly_dig.iloc[-1]["mom_pp"]) else 0.0
latest_yoy = float(monthly_dig.iloc[-1]["yoy_pp"]) if len(monthly_dig) >= 13 and pd.notna(monthly_dig.iloc[-1]["yoy_pp"]) else None

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    render_kpi_card("Digital Collection Value", format_inr_compact(dig_val), f"of {format_inr_compact(tot_val)} total")
with k2:
    render_kpi_card("Digital Txn Count", format_indian_int(dig_tx), f"of {format_indian_int(tot_tx)} txns")
with k3:
    render_kpi_card("Digital Share (Value)", f"{dig_val_pct:.2f}%", f"<span class='fs-badge-blue'>MoM {latest_mom:+.2f} pp</span>")
with k4:
    yoy_str = f"{latest_yoy:+.2f} pp" if latest_yoy is not None else "N/A (<13m)"
    render_kpi_card("Digital Share (Count)", f"{dig_cnt_pct:.2f}%", f"YoY (Val): {yoy_str}")
with k5:
    render_kpi_card("UPI Share (Value)", f"{upi_pct:.2f}%", format_inr_compact(upi_val))
with k6:
    render_kpi_card("Cash Share (Value)", f"{cash_pct:.2f}%", format_inr_compact(cash_val))

st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

# Automated Business Insight Panel (100% query-driven)
top_upi_state = state_upi_rank.iloc[0] if not state_upi_rank.empty else None
fastest_state = state_upi_rank.sort_values("upi_growth_pp", ascending=False).iloc[0] if not state_upi_rank.empty else None
top_prod = prod_dig.iloc[0] if not prod_dig.empty else None
top_cash_branch = branch_intel.iloc[0] if not branch_intel.empty else None

if len(branch_intel) >= 3:
    r_val, p_val = stats.pearsonr(branch_intel["digital_share_pct"], branch_intel["collection_efficiency_pct"])
    dig_dom = branch_intel[branch_intel["digital_share_pct"] >= 50.0]["collection_efficiency_pct"].mean()
    cash_dom = branch_intel[branch_intel["digital_share_pct"] < 50.0]["collection_efficiency_pct"].mean()
    corr_text = (
        f"Branches with higher digital adoption show a positive association with collection efficiency "
        f"(Pearson <code>r = {r_val:.2f}</code>, <code>p = {p_val:.4f}</code>; digitally dominated branches average "
        f"<strong>{dig_dom:.2f}%</strong> vs <strong>{cash_dom:.2f}%</strong> for cash-dominated branches). "
        f"<em>Note: Correlation does not imply causation—urban/semi-urban branch tiers and borrower income profiles confound both metrics.</em>"
    )
else:
    r_val, p_val = 0.0, 1.0
    corr_text = "Select at least 3 branches to compute cross-branch correlation."

insights_html = "<ul>"
if top_upi_state is not None:
    insights_html += f"<li><strong>State UPI Leader:</strong> <strong>{top_upi_state['state_name']}</strong> recorded the highest UPI adoption at <strong>{top_upi_state['upi_share_pct']:.2f}%</strong> (₹{top_upi_state['upi_cr']:.2f} Cr); <strong>{fastest_state['state_name']}</strong> achieved the fastest UPI expansion (<strong>{fastest_state['upi_growth_pp']:+.2f} pp</strong> over the period).</li>"
if top_prod is not None:
    insights_html += f"<li><strong>Product Digital Leader:</strong> <strong>{top_prod['product_name']}</strong> leads digital adoption at <strong>{top_prod['digital_val_pct']:.2f}%</strong> by value (<strong>{top_prod['digital_cnt_pct']:.2f}%</strong> by count).</li>"
if top_cash_branch is not None:
    insights_html += f"<li><strong>Highest Cash Dependency:</strong> <strong>{top_cash_branch['branch_name']}</strong> ({top_cash_branch['state_name']}, {top_cash_branch['tier']}) remains <strong>{top_cash_branch['cash_share_pct']:.2f}%</strong> cash-dependent (₹{top_cash_branch['cash_cr']:.2f} Cr cash).</li>"
insights_html += f"<li><strong>Digital vs Collection Efficiency:</strong> {corr_text}</li></ul>"

st.markdown(f"<div class='fs-insight-box'><h4>Automated Digital Intelligence Insights</h4>{insights_html}</div>", unsafe_allow_html=True)

# Question A: Which states are adopting UPI faster?
st.markdown("<div class='fs-section-title'>A. Which states are adopting UPI faster?</div>", unsafe_allow_html=True)
qa1, qa2 = st.columns([1.4, 1])
with qa1:
    fig_upi = px.line(
        state_upi_trend, x="reporting_month", y="upi_share_pct", color="state_name",
        title="Monthly UPI Adoption Share by State (%)",
    )
    style_plotly(fig_upi, height=340, y_title="UPI Share (%)", x_title="Reporting Month")
    fig_upi.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig_upi, width="stretch")

with qa2:
    st.markdown("**Ranked State UPI Leaderboard**")
    lb = state_upi_rank.rename(columns={
        "state_name": "State",
        "upi_share_pct": "UPI Share (%)",
        "upi_growth_pp": "Period Growth (pp)",
        "digital_share_pct": "Total Digital (%)",
        "upi_cr": "UPI Value (₹ Cr)",
    })
    st.dataframe(lb, width="stretch", hide_index=True, height=300)

# Question B: Which loan products have the highest digital adoption?
st.markdown("<div class='fs-section-title'>B. Which loan products have the highest digital adoption?</div>", unsafe_allow_html=True)
qb1, qb2 = st.columns([1.3, 1])
with qb1:
    fig_prod = go.Figure()
    for col_name, lbl, color in [
        ("upi_pct", "UPI", CHANNEL_COLORS["UPI"]),
        ("bt_pct", "Bank Transfer", CHANNEL_COLORS["Bank Transfer"]),
        ("dc_pct", "Debit Card", CHANNEL_COLORS["Debit Card"]),
        ("cash_pct", "Cash", CHANNEL_COLORS["Cash"]),
    ]:
        fig_prod.add_trace(go.Bar(
            y=prod_dig["product_name"], x=prod_dig[col_name],
            name=lbl, orientation="h", marker_color=color,
            hovertemplate=f"%{{y}}<br>{lbl}: %{{x:.2f}}%<extra></extra>",
        ))
    fig_prod.update_layout(title="Payment Channel Mix by Loan Product (%)", barmode="stack", yaxis=dict(autorange="reversed"))
    style_plotly(fig_prod, height=330, x_title="Share of Collections (%)", y_title="")
    fig_prod.update_xaxes(ticksuffix="%", range=[0, 100])
    st.plotly_chart(fig_prod, width="stretch")

with qb2:
    st.markdown("**Product Digital Adoption (Value & Count)**")
    p_tbl = prod_dig[["product_name", "digital_val_pct", "digital_cnt_pct", "total_tx", "total_cr"]].rename(columns={
        "product_name": "Loan Product",
        "digital_val_pct": "Digital Val (%)",
        "digital_cnt_pct": "Digital Cnt (%)",
        "total_tx": "Total Txns",
        "total_cr": "Total Value (₹ Cr)",
    })
    st.dataframe(p_tbl, width="stretch", hide_index=True, height=290)

# Question C: Are digital payments associated with better collection efficiency?
st.markdown("<div class='fs-section-title'>C. Are digital payments associated with better collection efficiency?</div>", unsafe_allow_html=True)
if len(branch_intel) >= 2:
    fig_sc = px.scatter(
        branch_intel,
        x="digital_share_pct",
        y="collection_efficiency_pct",
        size="coll_cr",
        color="tier",
        hover_name="branch_name",
        hover_data={"state_name": True, "digital_share_pct": ":.2f", "collection_efficiency_pct": ":.2f", "coll_cr": ":.2f"},
        color_discrete_map={"Urban": BLUE_DIGITAL, "Semi-Urban": EMERALD, "Rural": RED_MUTED},
        title=f"Branch Digital Adoption vs Collection Efficiency (Pearson r = {r_val:.2f})",
    )
    # Add OLS trendline
    m_slope, b_int = np.polyfit(branch_intel["digital_share_pct"], branch_intel["collection_efficiency_pct"], 1)
    x_line = np.linspace(branch_intel["digital_share_pct"].min(), branch_intel["digital_share_pct"].max(), 50)
    fig_sc.add_trace(go.Scatter(
        x=x_line, y=m_slope * x_line + b_int,
        mode="lines", name="OLS Trendline", line=dict(color=NAVY, width=1.8, dash="dash"),
    ))
    style_plotly(fig_sc, height=380, x_title="Digital Collection Share (%)", y_title="Collection Efficiency (%)")
    fig_sc.update_xaxes(ticksuffix="%")
    fig_sc.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig_sc, width="stretch")

# Question D: Which branches still depend heavily on cash?
st.markdown("<div class='fs-section-title'>D. Which branches still depend heavily on cash?</div>", unsafe_allow_html=True)
qd1, qd2 = st.columns([1, 1.3])
with qd1:
    fig_cash = go.Figure(go.Bar(
        x=branch_intel["cash_share_pct"],
        y=branch_intel["branch_name"],
        orientation="h",
        marker_color=[RED_MUTED if v >= 50 else (SLATE_CASH if v >= 35 else BLUE_DIGITAL) for v in branch_intel["cash_share_pct"]],
        text=[f"{v:.1f}%" for v in branch_intel["cash_share_pct"]],
        textposition="outside",
    ))
    fig_cash.update_layout(title="Branch Cash Dependency Ranking (%)", yaxis=dict(autorange="reversed"))
    style_plotly(fig_cash, height=560, x_title="Cash Share (%)", y_title="")
    fig_cash.update_xaxes(ticksuffix="%", range=[0, 100])
    st.plotly_chart(fig_cash, width="stretch")

with qd2:
    piv_hm = branch_hm.pivot(index="branch_name", columns="yq", values="digital_pct")
    # Order branches by overall digital share ascending (cash-heavy at top)
    order_br = [b for b in branch_intel["branch_name"].tolist() if b in piv_hm.index]
    piv_hm = piv_hm.reindex(order_br)
    fig_bhm = go.Figure(go.Heatmap(
        z=piv_hm.values,
        x=piv_hm.columns.tolist(),
        y=piv_hm.index.tolist(),
        colorscale="Blues",
        zmin=15,
        zmax=85,
        hovertemplate="Branch: %{y}<br>Quarter: %{x}<br>Digital Share: %{z:.1f}%<extra></extra>",
    ))
    fig_bhm.update_layout(title="Branch-Level Digital Adoption Heatmap (Quarterly %)")
    style_plotly(fig_bhm, height=560, x_title="Quarter", y_title="")
    fig_bhm.update_yaxes(autorange="reversed")
    st.plotly_chart(fig_bhm, width="stretch")
