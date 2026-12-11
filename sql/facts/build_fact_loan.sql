-- =============================================================================
-- Fact Table: fact_loan
-- Grain: One row per unique valid loan (loan_key / loan_id)
-- =============================================================================

INSERT INTO fact_loan (
    loan_key,
    loan_id,
    borrower_id,
    disbursement_date_key,
    disbursement_date,
    branch_key,
    state_key,
    product_key,
    segment_key,
    loan_amount,
    tenure_months,
    emi_amount,
    instalments_due,
    instalments_paid,
    outstanding_principal,
    days_past_due,
    loan_status
)
SELECT
    ROW_NUMBER() OVER (ORDER BY l.loan_id) AS loan_key,
    l.loan_id,
    l.borrower_id,
    d.date_key AS disbursement_date_key,
    l.disbursement_date,
    b.branch_key,
    b.state_key,
    p.product_key,
    seg.segment_key,
    l.loan_amount,
    l.tenure_months,
    l.emi_amount,
    l.instalments_due,
    l.instalments_paid,
    l.outstanding_principal,
    l.days_past_due,
    l.loan_status
FROM stg_loans l
INNER JOIN dim_date d ON l.disbursement_date = d.full_date
INNER JOIN dim_branch b ON l.branch_id = b.branch_id
INNER JOIN dim_loan_product p ON l.product_name = p.product_name
INNER JOIN dim_borrower_segment seg ON l.borrower_segment = seg.segment_name;
