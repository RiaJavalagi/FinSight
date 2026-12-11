-- =============================================================================
-- Fact Table: fact_loan_monthly_snapshot
-- Grain: One row per loan per reporting month from disbursement month through 2026-06
-- =============================================================================

INSERT INTO fact_loan_monthly_snapshot (
    snapshot_key,
    loan_key,
    loan_id,
    reporting_month,
    month_end_date_key,
    branch_key,
    state_key,
    product_key,
    segment_key,
    months_on_book,
    scheduled_due_in_month,
    collections_in_month,
    instalments_due,
    instalments_paid,
    outstanding_principal,
    days_past_due,
    overdue_amount,
    dpd_bucket
)
WITH month_spine AS (
    SELECT
        year_month AS reporting_month,
        MAX(date_key) AS month_end_date_key,
        MAX(full_date) AS month_end_date,
        DATE_TRUNC('month', MAX(full_date))::DATE AS month_start_date
    FROM dim_date
    GROUP BY year_month
),
loan_months AS (
    SELECT
        fl.loan_key,
        fl.loan_id,
        fl.disbursement_date,
        fl.branch_key,
        fl.state_key,
        fl.product_key,
        fl.segment_key,
        fl.loan_amount,
        fl.tenure_months,
        fl.emi_amount,
        ROUND(fl.emi_amount * fl.tenure_months, 2) AS total_obligation,
        fl.loan_amount / (fl.emi_amount * fl.tenure_months) AS principal_ratio,
        ms.reporting_month,
        ms.month_end_date_key,
        ms.month_end_date,
        DATEDIFF('month', DATE_TRUNC('month', fl.disbursement_date)::DATE, ms.month_start_date)::INTEGER AS mob
    FROM fact_loan fl
    INNER JOIN month_spine ms
        ON ms.month_start_date >= DATE_TRUNC('month', fl.disbursement_date)::DATE
),
monthly_rep AS (
    SELECT
        fr.loan_key,
        d.year_month AS reporting_month,
        ROUND(SUM(fr.payment_amount), 2) AS collections_in_month
    FROM fact_repayment fr
    INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
    GROUP BY fr.loan_key, d.year_month
),
running AS (
    SELECT
        lm.*,
        COALESCE(mr.collections_in_month, 0.0) AS collections_in_month,
        ROUND(
            SUM(COALESCE(mr.collections_in_month, 0.0)) OVER (
                PARTITION BY lm.loan_key
                ORDER BY lm.reporting_month
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ),
            2
        ) AS cum_paid,
        ROUND(
            COALESCE(
                SUM(COALESCE(mr.collections_in_month, 0.0)) OVER (
                    PARTITION BY lm.loan_key
                    ORDER BY lm.reporting_month
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                ),
                0.0
            ),
            2
        ) AS prev_cum_paid,
        LEAST(lm.mob, lm.tenure_months) AS instalments_due_calc
    FROM loan_months lm
    LEFT JOIN monthly_rep mr
        ON lm.loan_key = mr.loan_key AND lm.reporting_month = mr.reporting_month
),
metrics AS (
    SELECT
        *,
        CASE
            WHEN mob >= 1 AND mob <= tenure_months AND prev_cum_paid < (total_obligation - 1.0)
                THEN emi_amount
            ELSE 0.0
        END AS scheduled_due_in_month,
        CASE
            WHEN cum_paid >= (total_obligation - 1.0) THEN instalments_due_calc
            ELSE LEAST(instalments_due_calc, CAST(FLOOR((cum_paid + 0.5) / emi_amount) AS INTEGER))
        END AS instalments_paid_calc,
        CASE
            WHEN cum_paid >= (total_obligation - 1.0) THEN 0.0
            ELSE GREATEST(0.0, ROUND(loan_amount - cum_paid * principal_ratio, 2))
        END AS outstanding_principal_calc,
        CASE
            WHEN cum_paid >= (total_obligation - 1.0) THEN 0.0
            ELSE GREATEST(0.0, ROUND(instalments_due_calc * emi_amount - cum_paid, 2))
        END AS overdue_amount_calc
    FROM running
),
with_dpd AS (
    SELECT
        *,
        CASE
            WHEN overdue_amount_calc <= 1.0 OR instalments_due_calc = 0 THEN 0
            ELSE GREATEST(
                0,
                DATEDIFF(
                    'day',
                    disbursement_date + (
                        (
                            instalments_due_calc
                            - CAST(CEIL(GREATEST(0.0, overdue_amount_calc - 1.0) / emi_amount) AS INTEGER)
                            + 1
                        ) * INTERVAL 1 MONTH
                    ),
                    month_end_date
                )::INTEGER
            )
        END AS dpd_calc
    FROM metrics
)
SELECT
    ROW_NUMBER() OVER (ORDER BY loan_key, reporting_month) AS snapshot_key,
    loan_key,
    loan_id,
    reporting_month,
    month_end_date_key,
    branch_key,
    state_key,
    product_key,
    segment_key,
    mob AS months_on_book,
    scheduled_due_in_month,
    collections_in_month,
    instalments_due_calc AS instalments_due,
    instalments_paid_calc AS instalments_paid,
    outstanding_principal_calc AS outstanding_principal,
    dpd_calc AS days_past_due,
    overdue_amount_calc AS overdue_amount,
    CASE
        WHEN dpd_calc = 0 THEN '0 DPD (Current)'
        WHEN dpd_calc <= 30 THEN '1-30 DPD'
        WHEN dpd_calc <= 60 THEN '31-60 DPD'
        WHEN dpd_calc <= 90 THEN '61-90 DPD'
        ELSE '90+ DPD (NPA)'
    END AS dpd_bucket
FROM with_dpd;
