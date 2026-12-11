-- =============================================================================
-- Fact Table: fact_repayment
-- Grain: One row per individual valid repayment transaction (payment_key / payment_id)
-- =============================================================================

INSERT INTO fact_repayment (
    payment_key,
    payment_id,
    loan_key,
    loan_id,
    payment_date_key,
    payment_date,
    branch_key,
    state_key,
    product_key,
    segment_key,
    payment_amount,
    payment_channel,
    is_digital,
    source_system
)
SELECT
    ROW_NUMBER() OVER (ORDER BY r.payment_date, r.payment_id) AS payment_key,
    r.payment_id,
    fl.loan_key,
    fl.loan_id,
    d.date_key AS payment_date_key,
    r.payment_date,
    fl.branch_key,
    fl.state_key,
    fl.product_key,
    fl.segment_key,
    r.payment_amount,
    r.payment_channel,
    r.is_digital,
    r.source_system
FROM stg_repayments r
INNER JOIN fact_loan fl ON r.loan_id = fl.loan_id
INNER JOIN dim_date d ON r.payment_date = d.full_date;
