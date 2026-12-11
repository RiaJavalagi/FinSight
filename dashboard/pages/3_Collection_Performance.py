"""Page 3 — Collection Performance."""

import plotly.graph_objects as go
import streamlit as st

from dashboard.utils import (
    BLUE_DIGITAL,
    CHANNEL_COLORS,
    EMERALD,
    NAVY,
    RED_MUTED,
    build_dim_where,
    format_indian_int,
    format_inr_compact,
    format_inr_full,
    render_kpi_card,
    render_topbar,
    run_query,
    style_plotly,
)

filters = st.session_state["active_filters"]
where_sql, dim_params = build_dim_where(filters)

ce_state = run_query(
    f"""
    SELECT
        s.state_name,
        ROUND(SUM(sn.scheduled_due_in_month) / 1e7, 2) AS due_cr,
        ROUND(SUM(sn.collections_in_month) / 1e7, 2) AS coll_cr,
        ROUND(100.0 * SUM(sn.collections_in_month) / NULLIF(SUM(sn.scheduled_due_in_month), 0.0), 2) AS ce_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month BETWEEN ? AND ? {where_sql}
    GROUP BY s.state_name
    ORDER BY ce_pct DESC
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

ce_branch = run_query(
    f"""
    SELECT
        b.branch_name,
        s.state_name,
        b.tier,
        ROUND(SUM(sn.scheduled_due_in_month) / 1e7, 2) AS due_cr,
        ROUND(SUM(sn.collections_in_month) / 1e7, 2) AS coll_cr,
        ROUND(100.0 * SUM(sn.collections_in_month) / NULLIF(SUM(sn.scheduled_due_in_month), 0.0), 2) AS ce_pct
    FROM fact_loan_monthly_snapshot sn
    INNER JOIN dim_state s ON sn.state_key = s.state_key
    INNER JOIN dim_branch b ON sn.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON sn.product_key = p.product_key
    WHERE sn.reporting_month BETWEEN ? AND ? {where_sql}
    GROUP BY b.branch_name, s.state_name, b.tier
    ORDER BY ce_pct DESC
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

monthly_ce = run_query(
    f"""
    SELECT
        sn.reporting_month,
        ROUND(SUM(sn.scheduled_due_in_month) / 1e7, 2) AS due_cr,
        ROUND(SUM(sn.collections_in_month) / 1e7, 2) AS coll_cr,
        ROUND(100.0 * SUM(sn.collections_in_month) / NULLIF(SUM(sn.scheduled_due_in_month), 0.0), 2) AS ce_pct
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

channel_df = run_query(
    f"""
    SELECT
        fr.payment_channel,
        COUNT(*) AS tx_count,
        ROUND(SUM(fr.payment_amount), 2) AS total_value,
        ROUND(AVG(fr.payment_amount), 2) AS avg_ticket_size,
        ROUND(100.0 * SUM(fr.payment_amount) / SUM(SUM(fr.payment_amount)) OVER (), 2) AS value_share_pct
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    INNER JOIN dim_state s ON fr.state_key = s.state_key
    INNER JOIN dim_branch b ON fr.branch_key = b.branch_key
    INNER JOIN dim_loan_product p ON fr.product_key = p.product_key
    WHERE d.year_month BETWEEN ? AND ? {where_sql}
    GROUP BY fr.payment_channel
    ORDER BY total_value DESC
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

render_topbar(
    "Collection Performance",
    "Scheduled dues vs actual recoveries, branch collection efficiency, and channel ticket sizes",
    filters,
    export_df=ce_branch,
    export_filename="finsight_collection_efficiency_branch.csv",
)

tot_due = float(ce_state["due_cr"].sum()) * 1e7 if not ce_state.empty else 0.0
tot_coll = float(ce_state["coll_cr"].sum()) * 1e7 if not ce_state.empty else 0.0
overall_ce = (tot_coll / tot_due * 100.0) if tot_due > 0 else 0.0
tot_tx = int(channel_df["tx_count"].sum()) if not channel_df.empty else 0
avg_ticket = (float(channel_df["total_value"].sum()) / tot_tx) if tot_tx > 0 else 0.0

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Scheduled Dues", format_inr_compact(tot_due), f"{filters['start_ym']} to {filters['end_ym']}")
with k2:
    render_kpi_card("Actual Collections", format_inr_compact(tot_coll), f"{format_indian_int(tot_tx)} transactions")
with k3:
    badge = "fs-badge-pos" if overall_ce >= 90.0 else "fs-badge-neg"
    render_kpi_card("Collection Efficiency", f"{overall_ce:.2f}%", f"<span class='{badge}'>Actual / Scheduled Due</span>")
with k4:
    render_kpi_card("Avg Payment Size", format_inr_full(avg_ticket), "Across all 4 channels")

st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

c1, c2 = st.columns(2)
with c1:
    fig_m = go.Figure()
    fig_m.add_trace(go.Bar(x=monthly_ce["reporting_month"], y=monthly_ce["due_cr"], name="Scheduled Due (₹ Cr)", marker_color="#CBD5E1"))
    fig_m.add_trace(go.Bar(x=monthly_ce["reporting_month"], y=monthly_ce["coll_cr"], name="Actual Collections (₹ Cr)", marker_color=NAVY))
    fig_m.add_trace(go.Scatter(
        x=monthly_ce["reporting_month"], y=monthly_ce["ce_pct"],
        name="Efficiency (%)", yaxis="y2", mode="lines+markers", line=dict(color=EMERALD, width=2.2),
    ))
    fig_m.update_layout(
        title="Monthly Collections vs Scheduled Dues",
        barmode="group",
        yaxis2=dict(title="Efficiency (%)", overlaying="y", side="right", showgrid=False, ticksuffix="%", range=[70, 108]),
    )
    style_plotly(fig_m, height=350, y_title="Amount (₹ Cr)", x_title="Reporting Month")
    st.plotly_chart(fig_m, width="stretch")

with c2:
    fig_st = go.Figure(go.Bar(
        x=ce_state["state_name"], y=ce_state["ce_pct"],
        marker_color=[EMERALD if v >= 92 else (BLUE_DIGITAL if v >= 88 else RED_MUTED) for v in ce_state["ce_pct"]],
        text=[f"{v:.2f}%" for v in ce_state["ce_pct"]],
        textposition="outside",
    ))
    fig_st.add_hline(y=90.0, line_dash="dash", line_color="#64748B", annotation_text="90% Benchmark")
    fig_st.update_layout(title="Collection Efficiency by State (%)")
    style_plotly(fig_st, height=350, y_title="Collection Efficiency (%)", x_title="State")
    fig_st.update_yaxes(ticksuffix="%", range=[70, 105])
    st.plotly_chart(fig_st, width="stretch")

c3, c4 = st.columns(2)
with c3:
    fig_ch = go.Figure(go.Bar(
        x=channel_df["payment_channel"],
        y=channel_df["value_share_pct"],
        marker_color=[CHANNEL_COLORS.get(ch, BLUE_DIGITAL) for ch in channel_df["payment_channel"]],
        text=[f"{v:.1f}%<br>({format_indian_int(n)} txns)" for v, n in zip(channel_df["value_share_pct"], channel_df["tx_count"])],
        textposition="outside",
    ))
    fig_ch.update_layout(title="Payment Channel Distribution (Value Share %)")
    style_plotly(fig_ch, height=340, y_title="Share of Collections (%)", x_title="Payment Channel")
    fig_ch.update_yaxes(ticksuffix="%", range=[0, max(channel_df["value_share_pct"].max() * 1.2, 20) if not channel_df.empty else 100])
    st.plotly_chart(fig_ch, width="stretch")

with c4:
    fig_tk = go.Figure(go.Bar(
        x=channel_df["payment_channel"],
        y=channel_df["avg_ticket_size"],
        marker_color=[CHANNEL_COLORS.get(ch, BLUE_DIGITAL) for ch in channel_df["payment_channel"]],
        text=[format_inr_full(v) for v in channel_df["avg_ticket_size"]],
        textposition="outside",
    ))
    fig_tk.update_layout(title="Average Payment Size by Channel (₹)")
    style_plotly(fig_tk, height=340, y_title="Average Ticket Size (₹)", x_title="Payment Channel")
    fig_tk.update_yaxes(range=[0, max(channel_df["avg_ticket_size"].max() * 1.18, 1000) if not channel_df.empty else 10000])
    st.plotly_chart(fig_tk, width="stretch")

fig_br = go.Figure(go.Bar(
    x=ce_branch["ce_pct"], y=ce_branch["branch_name"], orientation="h",
    marker_color=[EMERALD if v >= 92 else (BLUE_DIGITAL if v >= 88 else RED_MUTED) for v in ce_branch["ce_pct"]],
    text=[f"{v:.2f}%" for v in ce_branch["ce_pct"]], textposition="outside",
))
fig_br.add_vline(x=90.0, line_dash="dash", line_color="#64748B")
fig_br.update_layout(title="Collection Efficiency by Branch (%)", yaxis=dict(autorange="reversed"))
style_plotly(fig_br, height=560, x_title="Collection Efficiency (%)", y_title="")
fig_br.update_xaxes(ticksuffix="%", range=[70, 104])
st.plotly_chart(fig_br, width="stretch")
