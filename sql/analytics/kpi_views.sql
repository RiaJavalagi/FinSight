-- =============================================================================
-- Analytical Views for FinSight KPI Engine & Digital Adoption Intelligence
-- =============================================================================

CREATE OR REPLACE VIEW vw_portfolio_kpis_monthly AS
SELECT
    s.reporting_month,
    COUNT(DISTINCT s.loan_key) AS active_loan_accounts,
    ROUND(SUM(s.outstanding_principal), 2) AS total_outstanding_principal,
    ROUND(SUM(CASE WHEN s.days_past_due > 30 THEN s.outstanding_principal ELSE 0.0 END), 2) AS par30_principal,
    ROUND(SUM(CASE WHEN s.days_past_due > 90 THEN s.outstanding_principal ELSE 0.0 END), 2) AS par90_principal,
    ROUND(
        100.0 * SUM(CASE WHEN s.days_past_due > 30 THEN s.outstanding_principal ELSE 0.0 END)
        / NULLIF(SUM(s.outstanding_principal), 0.0),
        2
    ) AS par30_pct,
    ROUND(
        100.0 * SUM(CASE WHEN s.days_past_due > 90 THEN s.outstanding_principal ELSE 0.0 END)
        / NULLIF(SUM(s.outstanding_principal), 0.0),
        2
    ) AS par90_pct,
    ROUND(SUM(s.scheduled_due_in_month), 2) AS total_scheduled_due,
    ROUND(SUM(s.collections_in_month), 2) AS total_collections,
    ROUND(
        100.0 * SUM(s.collections_in_month) / NULLIF(SUM(s.scheduled_due_in_month), 0.0),
        2
    ) AS collection_efficiency_pct
FROM fact_loan_monthly_snapshot s
GROUP BY s.reporting_month
ORDER BY s.reporting_month;

CREATE OR REPLACE VIEW vw_digital_adoption_monthly AS
WITH monthly AS (
    SELECT
        d.year_month AS reporting_month,
        COUNT(*) AS total_tx_count,
        ROUND(SUM(r.payment_amount), 2) AS total_collection_value,
        SUM(CASE WHEN r.is_digital THEN 1 ELSE 0 END) AS digital_tx_count,
        ROUND(SUM(CASE WHEN r.is_digital THEN r.payment_amount ELSE 0.0 END), 2) AS digital_collection_value,
        ROUND(SUM(CASE WHEN r.payment_channel = 'UPI' THEN r.payment_amount ELSE 0.0 END), 2) AS upi_value,
        ROUND(SUM(CASE WHEN r.payment_channel = 'Cash' THEN r.payment_amount ELSE 0.0 END), 2) AS cash_value,
        ROUND(SUM(CASE WHEN r.payment_channel = 'Bank Transfer' THEN r.payment_amount ELSE 0.0 END), 2) AS bank_transfer_value,
        ROUND(SUM(CASE WHEN r.payment_channel = 'Debit Card' THEN r.payment_amount ELSE 0.0 END), 2) AS debit_card_value,
        ROUND(100.0 * SUM(CASE WHEN r.is_digital THEN r.payment_amount ELSE 0.0 END) / NULLIF(SUM(r.payment_amount), 0.0), 2) AS digital_value_share_pct,
        ROUND(100.0 * SUM(CASE WHEN r.is_digital THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS digital_count_share_pct,
        ROUND(100.0 * SUM(CASE WHEN r.payment_channel = 'UPI' THEN r.payment_amount ELSE 0.0 END) / NULLIF(SUM(r.payment_amount), 0.0), 2) AS upi_value_share_pct,
        ROUND(100.0 * SUM(CASE WHEN r.payment_channel = 'Cash' THEN r.payment_amount ELSE 0.0 END) / NULLIF(SUM(r.payment_amount), 0.0), 2) AS cash_value_share_pct,
        ROUND(100.0 * SUM(CASE WHEN r.payment_channel = 'Bank Transfer' THEN r.payment_amount ELSE 0.0 END) / NULLIF(SUM(r.payment_amount), 0.0), 2) AS bank_transfer_value_share_pct
    FROM fact_repayment r
    INNER JOIN dim_date d ON r.payment_date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    *,
    ROUND(digital_value_share_pct - LAG(digital_value_share_pct, 1) OVER (ORDER BY reporting_month), 2) AS mom_digital_share_diff_pp,
    ROUND(digital_value_share_pct - LAG(digital_value_share_pct, 12) OVER (ORDER BY reporting_month), 2) AS yoy_digital_share_diff_pp
FROM monthly
ORDER BY reporting_month;

CREATE OR REPLACE VIEW vw_vintage_curves AS
WITH cohort_loans AS (
    SELECT
        fl.loan_key,
        d.year_month AS cohort_month,
        fl.emi_amount,
        fl.tenure_months
    FROM fact_loan fl
    INNER JOIN dim_date d ON fl.disbursement_date_key = d.date_key
),
loan_mob AS (
    SELECT
        s.loan_key,
        cl.cohort_month,
        s.months_on_book,
        LEAST(s.months_on_book, cl.tenure_months) * cl.emi_amount AS cum_scheduled_due_at_mob,
        SUM(s.collections_in_month) OVER (
            PARTITION BY s.loan_key
            ORDER BY s.months_on_book
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cum_repayments_at_mob
    FROM fact_loan_monthly_snapshot s
    INNER JOIN cohort_loans cl ON s.loan_key = cl.loan_key
    WHERE s.months_on_book >= 1
)
SELECT
    cohort_month,
    months_on_book,
    COUNT(DISTINCT loan_key) AS cohort_loan_count,
    ROUND(SUM(cum_repayments_at_mob), 2) AS cumulative_repayments,
    ROUND(SUM(cum_scheduled_due_at_mob), 2) AS cumulative_scheduled_due,
    ROUND(
        100.0 * SUM(cum_repayments_at_mob) / NULLIF(SUM(cum_scheduled_due_at_mob), 0.0),
        2
    ) AS vintage_repayment_rate_pct
FROM loan_mob
GROUP BY cohort_month, months_on_book
ORDER BY cohort_month, months_on_book;
