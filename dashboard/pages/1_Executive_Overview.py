"""Page 1 — Executive Overview."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.utils import (
    BLUE_DIGITAL,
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

# 1. KPI Queries
loan_kpi = run_query(
    f"""
    SELECT
        COUNT(*) AS total_loans,
        COALESCE(SUM(fl.loan_amount), 0.0) AS total_disbursed
    FROM fact_loan fl
    INNER JOIN dim_date d ON fl.disbursement_date_key = d.date_key
    INNER JOIN dim_state s ON fl.state_key = s.state_key
    INNER JOIN dim_branch b ON fl.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fl.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
).iloc[0]

snap_kpi = run_query(
    f"""
    SELECT
        COALESCE(SUM(sn.outstanding_principal), 0.0) AS outstanding_portfolio,
        COALESCE(SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END), 0.0) AS par30_amt,
        COALESCE(SUM(CASE WHEN sn.days_past_due > 90 THEN sn.outstanding_principal ELSE 0.0 END), 0.0) AS par90_amt
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    """,
    tuple([filters["end_ym"], *dim_params]),
).iloc[0]

coll_kpi = run_query(
    f"""
    SELECT
        COALESCE(SUM(sn.scheduled_due_in_month), 0.0) AS total_due,
        COALESCE(SUM(sn.collections_in_month), 0.0) AS total_coll
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month BETWEEN ? AND ? {where_sql}
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
).iloc[0]

dig_kpi = run_query(
    f"""
    SELECT
        COALESCE(SUM(fr.payment_amount), 0.0) AS total_pay,
        COALESCE(SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END), 0.0) AS digital_pay,
        COUNT(*) AS total_tx,
        SUM(CASE WHEN fr.is_digital THEN 1 ELSE 0 END) AS digital_tx
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
).iloc[0]

out_port = float(snap_kpi["outstanding_portfolio"])
par30_pct = (float(snap_kpi["par30_amt"]) / out_port * 100.0) if out_port > 0 else 0.0
par90_pct = (float(snap_kpi["par90_amt"]) / out_port * 100.0) if out_port > 0 else 0.0
coll_eff_pct = (float(coll_kpi["total_coll"]) / float(coll_kpi["total_due"]) * 100.0) if float(coll_kpi["total_due"]) > 0 else 0.0
dig_share_pct = (float(dig_kpi["digital_pay"]) / float(dig_kpi["total_pay"]) * 100.0) if float(dig_kpi["total_pay"]) > 0 else 0.0

# 2. Trend & Breakdown Queries
disb_trend = run_query(
    f"""
    SELECT
        d.year_month AS month,
        COUNT(*) AS loan_count,
        ROUND(SUM(fl.loan_amount) / 1e7, 2) AS disbursed_cr
    FROM fact_loan fl
    INNER JOIN dim_date d ON fl.disbursement_date_key = d.date_key
    INNER JOIN dim_state s ON fl.state_key = s.state_key
    INNER JOIN dim_branch b ON fl.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fl.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY d.year_month
    ORDER BY d.year_month
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

coll_trend = run_query(
    f"""
    SELECT
        d.year_month AS month,
        ROUND(SUM(CASE WHEN fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / 1e7, 2) AS digital_cr,
        ROUND(SUM(CASE WHEN NOT fr.is_digital THEN fr.payment_amount ELSE 0.0 END) / 1e7, 2) AS cash_cr
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY d.year_month
    ORDER BY d.year_month
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

health_df = run_query(
    f"""
    SELECT
        sn.dpd_bucket,
        COUNT(*) AS loan_accounts,
        ROUND(SUM(sn.outstanding_principal) / 1e7, 2) AS outstanding_cr
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    GROUP BY sn.dpd_bucket
    """,
    tuple([filters["end_ym"], *dim_params]),
)

state_df = run_query(
    f"""
    SELECT
        s.state_name,
        COUNT(*) AS accounts,
        ROUND(SUM(sn.outstanding_principal) / 1e7, 2) AS outstanding_cr,
        ROUND(
            100.0 * SUM(CASE WHEN sn.days_past_due > 30 THEN sn.outstanding_principal ELSE 0.0 END)
            / NULLIF(SUM(sn.outstanding_principal), 0.0),
            2
        ) AS par30_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month = ? {where_sql}
    GROUP BY s.state_name
    ORDER BY outstanding_cr DESC
    """,
    tuple([filters["end_ym"], *dim_params]),
)

render_topbar(
    "Executive Overview",
    f"Portfolio health, disbursement scale, and digital collection velocity as of {filters['end_ym']}",
    filters,
    export_df=state_df,
    export_filename="finsight_executive_state_summary.csv",
)

# KPI Row (7 key metrics)
cols = st.columns(7)
with cols[0]:
    render_kpi_card("Total Loans", format_indian_int(loan_kpi["total_loans"]), "<span class='fs-badge-blue'>Disbursed in period</span>")
with cols[1]:
    render_kpi_card("Total Disbursed", format_inr_compact(loan_kpi["total_disbursed"]), "Sanctioned principal")
with cols[2]:
    render_kpi_card("Outstanding Portfolio", format_inr_compact(out_port), f"As of {filters['end_ym']}")
with cols[3]:
    badge = "fs-badge-pos" if par30_pct < 8.5 else "fs-badge-neg"
    render_kpi_card("PAR30", f"{par30_pct:.2f}%", f"<span class='{badge}'>{format_inr_compact(snap_kpi['par30_amt'])}</span>")
with cols[4]:
    badge90 = "fs-badge-pos" if par90_pct < 4.5 else "fs-badge-neg"
    render_kpi_card("PAR90", f"{par90_pct:.2f}%", f"<span class='{badge90}'>{format_inr_compact(snap_kpi['par90_amt'])}</span>")
with cols[5]:
    ce_badge = "fs-badge-pos" if coll_eff_pct >= 90.0 else "fs-badge-neg"
    render_kpi_card("Collection Efficiency", f"{coll_eff_pct:.2f}%", f"<span class='{ce_badge}'>{format_inr_compact(coll_kpi['total_coll'])}</span>")
with cols[6]:
    render_kpi_card("Digital Share (Val)", f"{dig_share_pct:.2f}%", f"<span class='fs-badge-blue'>{format_indian_int(dig_kpi['digital_tx'])} digital txns</span>")

st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

# Charts Row 1
c1, c2 = st.columns(2)
with c1:
    fig_disb = go.Figure()
    fig_disb.add_trace(go.Bar(
        x=disb_trend["month"], y=disb_trend["disbursed_cr"],
        name="Disbursed (₹ Cr)", marker_color=NAVY, opacity=0.9,
        hovertemplate="Month: %{x}<br>Disbursed: ₹%{y:.2f} Cr<extra></extra>",
    ))
    fig_disb.add_trace(go.Scatter(
        x=disb_trend["month"], y=disb_trend["loan_count"],
        name="Loan Count", yaxis="y2", mode="lines+markers",
        line=dict(color=BLUE_DIGITAL, width=2.2), marker=dict(size=5),
        hovertemplate="Month: %{x}<br>Loans: %{y:,}<extra></extra>",
    ))
    fig_disb.update_layout(
        title="Monthly Disbursement Trend (₹ Cr & Volume)",
        yaxis2=dict(title="Loan Count", overlaying="y", side="right", showgrid=False, tickfont=dict(size=11)),
    )
    style_plotly(fig_disb, height=340, y_title="Disbursed (₹ Cr)", x_title="Disbursement Month")
    st.plotly_chart(fig_disb, width="stretch")

with c2:
    fig_coll = go.Figure()
    fig_coll.add_trace(go.Scatter(
        x=coll_trend["month"], y=coll_trend["digital_cr"],
        name="Digital Collections (₹ Cr)", stackgroup="one",
        mode="lines", line=dict(width=1.5, color=BLUE_DIGITAL), fillcolor="rgba(37, 99, 235, 0.25)",
        hovertemplate="Month: %{x}<br>Digital: ₹%{y:.2f} Cr<extra></extra>",
    ))
    fig_coll.add_trace(go.Scatter(
        x=coll_trend["month"], y=coll_trend["cash_cr"],
        name="Cash Collections (₹ Cr)", stackgroup="one",
        mode="lines", line=dict(width=1.5, color=SLATE_CASH), fillcolor="rgba(100, 116, 139, 0.22)",
        hovertemplate="Month: %{x}<br>Cash: ₹%{y:.2f} Cr<extra></extra>",
    ))
    fig_coll.update_layout(title="Monthly Collection Trend (Digital vs Cash, ₹ Cr)")
    style_plotly(fig_coll, height=340, y_title="Collections (₹ Cr)", x_title="Payment Month")
    st.plotly_chart(fig_coll, width="stretch")

# Charts Row 2
c3, c4 = st.columns(2)
with c3:
    bucket_order = ["0 DPD (Current)", "1-30 DPD", "31-60 DPD", "61-90 DPD", "90+ DPD (NPA)"]
    health_df["sort_idx"] = health_df["dpd_bucket"].apply(lambda x: bucket_order.index(x) if x in bucket_order else 99)
    health_df = health_df.sort_values("sort_idx")
    colors = [EMERALD if b == "0 DPD (Current)" else (BLUE_DIGITAL if b == "1-30 DPD" else ("#D97706" if "31-60" in b else ("#EA580C" if "61-90" in b else RED_MUTED))) for b in health_df["dpd_bucket"]]

    fig_health = go.Figure(go.Bar(
        x=health_df["outstanding_cr"],
        y=health_df["dpd_bucket"],
        orientation="h",
        marker_color=colors,
        text=[f"₹{v:.2f} Cr ({n:,} accts)" for v, n in zip(health_df["outstanding_cr"], health_df["loan_accounts"])],
        textposition="auto",
        hovertemplate="%{y}<br>Outstanding: ₹%{x:.2f} Cr<extra></extra>",
    ))
    fig_health.update_layout(title=f"Portfolio Health Overview by DPD Bucket ({filters['end_ym']})", yaxis=dict(autorange="reversed"))
    style_plotly(fig_health, height=340, x_title="Outstanding Principal (₹ Cr)", y_title="")
    st.plotly_chart(fig_health, width="stretch")

with c4:
    fig_state = go.Figure()
    fig_state.add_trace(go.Bar(
        x=state_df["state_name"], y=state_df["outstanding_cr"],
        name="Outstanding (₹ Cr)", marker_color=NAVY,
        hovertemplate="State: %{x}<br>Outstanding: ₹%{y:.2f} Cr<extra></extra>",
    ))
    fig_state.add_trace(go.Scatter(
        x=state_df["state_name"], y=state_df["par30_pct"],
        name="PAR30 (%)", yaxis="y2", mode="lines+markers",
        line=dict(color=RED_MUTED, width=2.4), marker=dict(size=7),
        hovertemplate="State: %{x}<br>PAR30: %{y:.2f}%<extra></extra>",
    ))
    fig_state.update_layout(
        title=f"State-Level Portfolio Distribution & PAR30 ({filters['end_ym']})",
        yaxis2=dict(title="PAR30 (%)", overlaying="y", side="right", showgrid=False, ticksuffix="%"),
    )
    style_plotly(fig_state, height=340, y_title="Outstanding Principal (₹ Cr)", x_title="State")
    st.plotly_chart(fig_state, width="stretch")
