"""Page 4 — Repayment Vintage Curves."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.utils import (
    BLUE_DIGITAL,
    EMERALD,
    NAVY,
    build_dim_where,
    render_topbar,
    run_query,
    style_plotly,
)

filters = st.session_state["active_filters"]
where_sql, dim_params = build_dim_where(filters)

vintage_df = run_query(
    f"""
    WITH cohort_loans AS (
        SELECT
            fl.loan_key,
            d.year_month AS cohort_month,
            fl.emi_amount,
            fl.tenure_months
        FROM fact_loan fl
        INNER JOIN dim_date d ON fl.disbursement_date_key = d.date_key
        INNER JOIN dim_state s ON fl.state_key = s.state_key
        INNER JOIN dim_branch b ON fl.branch_key = b.branch_key
        INNER JOIN dim_loan_product p ON fl.product_key = p.product_key
        WHERE d.year_month BETWEEN ? AND ? {where_sql}
    ),
    loan_mob AS (
        SELECT
            sn.loan_key,
            cl.cohort_month,
            sn.months_on_book,
            LEAST(sn.months_on_book, cl.tenure_months) * cl.emi_amount AS cum_scheduled_due_at_mob,
            SUM(sn.collections_in_month) OVER (
                PARTITION BY sn.loan_key
                ORDER BY sn.months_on_book
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS cum_repayments_at_mob
        FROM fact_loan_monthly_snapshot sn
        INNER JOIN cohort_loans cl ON sn.loan_key = cl.loan_key
        WHERE sn.months_on_book >= 1
    )
    SELECT
        cohort_month,
        months_on_book,
        COUNT(DISTINCT loan_key) AS cohort_loans,
        ROUND(100.0 * SUM(cum_repayments_at_mob) / NULLIF(SUM(cum_scheduled_due_at_mob), 0.0), 2) AS vintage_rate_pct
    FROM loan_mob
    GROUP BY cohort_month, months_on_book
    ORDER BY cohort_month, months_on_book
    """,
    tuple([filters["start_ym"], filters["end_ym"], *dim_params]),
)

render_topbar(
    "Repayment Vintage",
    "Cohort-level cumulative repayment curves by Months on Book (MOB)",
    filters,
    export_df=vintage_df,
    export_filename="finsight_repayment_vintage_curves.csv",
)

st.markdown(
    """
    <div class="fs-insight-box">
        <h4>Methodology: Cohort Vintage Repayment Rate</h4>
        <ul>
            <li><strong>Cohort Definition:</strong> Loans grouped by disbursement calendar month (<code>YYYY-MM</code>).</li>
            <li><strong>Formula:</strong> <code>Cumulative Repayments Received by MOB / Total Scheduled EMI Due by MOB × 100</code>.</li>
        </ul>
    </div>
    """,
    unsafe_allow_html=True,
)

if vintage_df.empty:
    st.warning("No vintage data available for the selected filter combination.")
else:
    all_cohorts = sorted(vintage_df["cohort_month"].unique().tolist())
    # Default to quarterly/spaced cohorts so the line chart is clean and readable
    default_cohorts = [c for idx, c in enumerate(all_cohorts) if idx % 3 == 0][:8]
    selected_cohorts = st.multiselect(
        "Select Disbursement Cohorts to Compare",
        all_cohorts,
        default=default_cohorts,
    )

    c1, c2 = st.columns(2)
    with c1:
        plot_df = vintage_df[vintage_df["cohort_month"].isin(selected_cohorts)] if selected_cohorts else vintage_df
        fig_v = px.line(
            plot_df,
            x="months_on_book",
            y="vintage_rate_pct",
            color="cohort_month",
            markers=False,
            title="Vintage Repayment Curves by Disbursement Cohort",
        )
        style_plotly(fig_v, height=380, y_title="Cumulative Repayment Rate (%)", x_title="Months on Book (MOB)")
        fig_v.update_yaxes(ticksuffix="%", range=[60, 105])
        st.plotly_chart(fig_v, width="stretch")

    with c2:
        mob_avg = vintage_df.groupby("months_on_book", as_index=False).agg(
            mean_rate=("vintage_rate_pct", "mean"),
            min_rate=("vintage_rate_pct", "min"),
            max_rate=("vintage_rate_pct", "max"),
        )
        fig_avg = go.Figure()
        fig_avg.add_trace(go.Scatter(
            x=mob_avg["months_on_book"], y=mob_avg["max_rate"],
            mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip",
        ))
        fig_avg.add_trace(go.Scatter(
            x=mob_avg["months_on_book"], y=mob_avg["min_rate"],
            mode="lines", line=dict(width=0), fill="tonexty",
            fillcolor="rgba(37, 99, 235, 0.14)", name="Cohort Min–Max Band",
        ))
        fig_avg.add_trace(go.Scatter(
            x=mob_avg["months_on_book"], y=mob_avg["mean_rate"],
            mode="lines+markers", name="Portfolio Average MOB Curve",
            line=dict(color=NAVY, width=2.5), marker=dict(size=5),
        ))
        fig_avg.update_layout(title="Average Month-on-Book (MOB) Repayment Performance")
        style_plotly(fig_avg, height=380, y_title="Repayment Rate (%)", x_title="Months on Book (MOB)")
        fig_avg.update_yaxes(ticksuffix="%", range=[60, 105])
        st.plotly_chart(fig_avg, width="stretch")

    # Cohort Comparison at MOB 6 & MOB 12
    comp_df = vintage_df[vintage_df["months_on_book"].isin([6, 12])].pivot(
        index="cohort_month", columns="months_on_book", values="vintage_rate_pct"
    ).reset_index()
    if not comp_df.empty:
        fig_cmp = go.Figure()
        if 6 in comp_df.columns:
            fig_cmp.add_trace(go.Bar(x=comp_df["cohort_month"], y=comp_df[6], name="MOB 6", marker_color=BLUE_DIGITAL))
        if 12 in comp_df.columns:
            fig_cmp.add_trace(go.Bar(x=comp_df["cohort_month"], y=comp_df[12], name="MOB 12", marker_color=EMERALD))
        fig_cmp.update_layout(title="Cohort Comparison at MOB 6 vs MOB 12 (%)", barmode="group")
        style_plotly(fig_cmp, height=320, y_title="Repayment Rate (%)", x_title="Disbursement Cohort")
        fig_cmp.update_yaxes(ticksuffix="%", range=[65, 103])
        st.plotly_chart(fig_cmp, width="stretch")

    # Repayment Vintage Heatmap
    piv = vintage_df[vintage_df["months_on_book"] <= 24].pivot(
        index="cohort_month", columns="months_on_book", values="vintage_rate_pct"
    )
    fig_hm = go.Figure(go.Heatmap(
        z=piv.values,
        x=[f"MOB {c}" for c in piv.columns],
        y=piv.index.tolist(),
        colorscale="Blues",
        zmin=75,
        zmax=100,
        hovertemplate="Cohort: %{y}<br>%{x}<br>Repayment Rate: %{z:.2f}%<extra></extra>",
    ))
    fig_hm.update_layout(title="Repayment Vintage Heatmap (Cohort × Months on Book)")
    style_plotly(fig_hm, height=540, x_title="Months on Book", y_title="Disbursement Cohort")
    fig_hm.update_yaxes(autorange="reversed")
    st.plotly_chart(fig_hm, width="stretch")
