"""Page 2 — Portfolio Risk Analytics."""

import plotly.graph_objects as go
import streamlit as st

from dashboard.utils import (
    BLUE_DIGITAL,
    DPD_COLORS,
    EMERALD,
    NAVY,
    RED_MUTED,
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

risk_trend = run_query(
    f"""
    SELECT
        sn.reporting_month,
        ROUND(SUM(sn.outstanding_principal) / 1e7, 2) AS outstanding_cr,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par30_pct,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 90 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par90_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month BETWEEN ? AND ? {where_sql}
    GROUP BY sn.reporting_month
    ORDER BY sn.reporting_month
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

state_risk = run_query(
    f"""
    SELECT
        s.state_name,
        ROUND(SUM(sn.outstanding_principal) / 1e7, 2) AS outstanding_cr,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par30_pct,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 90 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par90_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    GROUP BY s.state_name
    ORDER BY par30_pct DESC
    """,
    tuple([filters["end_ym"], *dim_params]),
)

branch_risk = run_query(
    f"""
    SELECT
        b.branch_id,
        b.branch_name,
        s.state_name,
        b.tier,
        COUNT(*) AS active_loans,
        ROUND(SUM(sn.outstanding_principal) / 1e7, 2) AS outstanding_cr,
        ROUND(SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END) / 1e5, 2) AS par30_lakh,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par30_pct,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 90 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par90_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    GROUP BY b.branch_id, b.branch_name, s.state_name, b.tier
    ORDER BY par30_pct DESC
    """,
    tuple([filters["end_ym"], *dim_params]),
)

prod_risk = run_query(
    f"""
    SELECT
        p.product_name,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par30_pct,
        ROUND(100.0 * SUM(CASE WHEN sn.days_past_due > 90 THEN sn.outstanding_principal ELSE 0.0 END) / NULLIF(SUM(sn.outstanding_principal), 0.0), 2) AS par90_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    GROUP BY p.product_name
    ORDER BY par30_pct DESC
    """,
    tuple([filters["end_ym"], *dim_params]),
)

dpd_dist = run_query(
    f"""
    SELECT
        sn.dpd_bucket,
        COUNT(*) AS loan_count,
        ROUND(SUM(sn.outstanding_principal), 2) AS outstanding_inr
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    GROUP BY sn.dpd_bucket
    """,
    tuple([filters["end_ym"], *dim_params]),
)

render_topbar(
    "Portfolio Risk",
    f"Delinquency trajectory, DPD bucket migration, and high-risk branch monitoring ({filters['end_ym']})",
    filters,
    export_df=branch_risk,
    export_filename="finsight_branch_risk_report.csv",
)

latest_par30 = float(risk_trend.iloc[-1]["par30_pct"]) if not risk_trend.empty else 0.0
latest_par90 = float(risk_trend.iloc[-1]["par90_pct"]) if not risk_trend.empty else 0.0
total_out = float(dpd_dist["outstanding_inr"].sum()) if not dpd_dist.empty else 0.0
npa_row = dpd_dist[dpd_dist["dpd_bucket"] == "90+ DPD (NPA)"]
npa_amt = float(npa_row["outstanding_inr"].sum()) if not npa_row.empty else 0.0
npa_cnt = int(npa_row["loan_count"].sum()) if not npa_row.empty else 0
high_risk_cnt = int((branch_risk["par30_pct"] > 9.0).sum()) if not branch_risk.empty else 0

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Closing PAR30", f"{latest_par30:.2f}%", "<span class='fs-badge-neg'>DPD > 30 share</span>")
with k2:
    render_kpi_card("Closing PAR90", f"{latest_par90:.2f}%", "<span class='fs-badge-neg'>DPD > 90 share</span>")
with k3:
    render_kpi_card("90+ DPD Exposure", format_inr_compact(npa_amt), f"{format_indian_int(npa_cnt)} NPA accounts")
with k4:
    render_kpi_card("Watchlist Branches (>9% PAR30)", str(high_risk_cnt), f"Out of {len(branch_risk)} active branches")

st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

c1, c2 = st.columns(2)
with c1:
    fig_tr = go.Figure()
    fig_tr.add_trace(go.Scatter(
        x=risk_trend["reporting_month"], y=risk_trend["par30_pct"],
        name="PAR30 (%)", mode="lines+markers", line=dict(color="#D97706", width=2.4),
        hovertemplate="Month: %{x}<br>PAR30: %{y:.2f}%<extra></extra>",
    ))
    fig_tr.add_trace(go.Scatter(
        x=risk_trend["reporting_month"], y=risk_trend["par90_pct"],
        name="PAR90 (%)", mode="lines+markers", line=dict(color=RED_MUTED, width=2.4),
        hovertemplate="Month: %{x}<br>PAR90: %{y:.2f}%<extra></extra>",
    ))
    fig_tr.update_layout(title="PAR30 & PAR90 Monthly Trend (%)")
    style_plotly(fig_tr, height=340, y_title="Portfolio at Risk (%)", x_title="Reporting Month")
    fig_tr.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig_tr, width="stretch")

with c2:
    fig_sr = go.Figure()
    fig_sr.add_trace(go.Bar(x=state_risk["state_name"], y=state_risk["par30_pct"], name="PAR30 (%)", marker_color="#D97706"))
    fig_sr.add_trace(go.Bar(x=state_risk["state_name"], y=state_risk["par90_pct"], name="PAR90 (%)", marker_color=RED_MUTED))
    fig_sr.update_layout(title=f"Risk by State ({filters['end_ym']})", barmode="group")
    style_plotly(fig_sr, height=340, y_title="Rate (%)", x_title="State")
    fig_sr.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig_sr, width="stretch")

c3, c4 = st.columns(2)
with c3:
    fig_pr = go.Figure()
    fig_pr.add_trace(go.Bar(x=prod_risk["product_name"], y=prod_risk["par30_pct"], name="PAR30 (%)", marker_color=NAVY))
    fig_pr.add_trace(go.Bar(x=prod_risk["product_name"], y=prod_risk["par90_pct"], name="PAR90 (%)", marker_color=RED_MUTED))
    fig_pr.update_layout(title=f"Risk by Loan Product ({filters['end_ym']})", barmode="group")
    style_plotly(fig_pr, height=340, y_title="Rate (%)", x_title="Loan Product")
    fig_pr.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig_pr, width="stretch")

with c4:
    bucket_order = ["0 DPD (Current)", "1-30 DPD", "31-60 DPD", "61-90 DPD", "90+ DPD (NPA)"]
    dpd_dist["sort_idx"] = dpd_dist["dpd_bucket"].apply(lambda x: bucket_order.index(x) if x in bucket_order else 99)
    dpd_dist = dpd_dist.sort_values("sort_idx")
    dpd_dist["share_pct"] = dpd_dist["outstanding_inr"] / max(total_out, 1.0) * 100.0
    fig_dpd = go.Figure(go.Bar(
        x=dpd_dist["dpd_bucket"],
        y=dpd_dist["share_pct"],
        marker_color=[DPD_COLORS.get(b, BLUE_DIGITAL) for b in dpd_dist["dpd_bucket"]],
        text=[f"{s:.1f}%<br>({n:,})" for s, n in zip(dpd_dist["share_pct"], dpd_dist["loan_count"])],
        textposition="outside",
        hovertemplate="%{x}<br>Share: %{y:.2f}%<extra></extra>",
    ))
    fig_dpd.update_layout(title=f"DPD Bucket Distribution (% of Outstanding Principal)")
    style_plotly(fig_dpd, height=340, y_title="Share of Outstanding (%)", x_title="DPD Bucket")
    fig_dpd.update_yaxes(ticksuffix="%", range=[0, max(dpd_dist["share_pct"].max() * 1.18, 10) if not dpd_dist.empty else 100])
    st.plotly_chart(fig_dpd, width="stretch")

# Risk by Branch Chart + High-Risk Table
fig_br = go.Figure(go.Bar(
    x=branch_risk["par30_pct"],
    y=branch_risk["branch_name"],
    orientation="h",
    marker_color=[RED_MUTED if v > 9.0 else ("#D97706" if v > 7.5 else NAVY) for v in branch_risk["par30_pct"]],
    text=[f"{v:.2f}%" for v in branch_risk["par30_pct"]],
    textposition="outside",
    hovertemplate="%{y}<br>PAR30: %{x:.2f}%<extra></extra>",
))
fig_br.update_layout(title=f"PAR30 Ranking Across Branches ({filters['end_ym']})", yaxis=dict(autorange="reversed"))
style_plotly(fig_br, height=560, x_title="PAR30 (%)", y_title="")
fig_br.update_xaxes(ticksuffix="%", range=[0, max(branch_risk["par30_pct"].max() * 1.15, 12) if not branch_risk.empty else 15])
st.plotly_chart(fig_br, width="stretch")

st.markdown("<div class='fs-section-title'>High-Risk Branch Identification & Exposure Watchlist</div>", unsafe_allow_html=True)
display_br = branch_risk.copy()
display_br["Risk Tier"] = display_br["par30_pct"].apply(lambda x: "High Risk (>9%)" if x > 9.0 else ("Elevated (7.5-9%)" if x > 7.5 else "Normal"))
display_br = display_br.rename(columns={
    "branch_id": "Branch ID",
    "branch_name": "Branch",
    "state_name": "State",
    "tier": "Tier",
    "active_loans": "Loans",
    "outstanding_cr": "Outstanding (₹ Cr)",
    "par30_lakh": "PAR30 Exposure (₹ L)",
    "par30_pct": "PAR30 (%)",
    "par90_pct": "PAR90 (%)",
})
st.dataframe(display_br, width="stretch", hide_index=True)
