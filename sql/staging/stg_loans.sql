-- =============================================================================
-- Staging Layer: Clean, deduplicate, repair, and quarantine raw_loans
-- =============================================================================

DELETE FROM audit_quarantine_loans;

-- 1. Quarantine invalid loan rows (never silently drop)
INSERT INTO audit_quarantine_loans (
    loan_id, borrower_id, disbursement_date, branch_id, branch_name, state,
    product_name, borrower_segment, loan_amount, outstanding_principal,
    instalments_due, instalments_paid, quarantine_reason
)
SELECT
    loan_id,
    borrower_id,
    disbursement_date,
    branch_id,
    branch_name,
    state,
    product_name,
    borrower_segment,
    loan_amount,
    outstanding_principal,
    instalments_due,
    instalments_paid,
    CASE
        WHEN loan_id IS NULL THEN 'NULL_PRIMARY_KEY'
        WHEN TRY_STRPTIME(disbursement_date, '%Y-%m-%d') IS NULL
             OR TRY_CAST(disbursement_date AS DATE) NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
            THEN 'INVALID_DISBURSEMENT_DATE'
        WHEN loan_amount IS NULL OR loan_amount <= 0 THEN 'NON_POSITIVE_LOAN_AMOUNT'
        WHEN outstanding_principal IS NULL OR outstanding_principal < 0 THEN 'NEGATIVE_OUTSTANDING_PRINCIPAL'
        WHEN instalments_paid > instalments_due THEN 'INSTALMENTS_PAID_EXCEEDS_DUE'
        ELSE 'OTHER_VALIDATION_ERROR'
    END AS quarantine_reason
FROM raw_loans
WHERE loan_id IS NULL
   OR TRY_STRPTIME(disbursement_date, '%Y-%m-%d') IS NULL
   OR TRY_CAST(disbursement_date AS DATE) NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
   OR loan_amount IS NULL OR loan_amount <= 0
   OR outstanding_principal IS NULL OR outstanding_principal < 0
   OR instalments_paid > instalments_due;

-- 2. Build deduplicated, repaired stg_loans
CREATE OR REPLACE TABLE stg_loans AS
WITH valid_candidates AS (
    SELECT
        TRIM(loan_id) AS loan_id,
        TRIM(borrower_id) AS borrower_id,
        TRY_CAST(disbursement_date AS DATE) AS disbursement_date,
        COALESCE(TRIM(r.branch_id), b_ref.branch_id) AS branch_id,
        COALESCE(TRIM(r.branch_name), b_ref.branch_name) AS branch_name,
        COALESCE(TRIM(r.state), b_ref.state_name) AS state_name,
        TRIM(product_name) AS product_name,
        TRIM(product_category) AS product_category,
        ROUND(interest_rate, 2) AS interest_rate,
        COALESCE(
            NULLIF(TRIM(borrower_segment), ''),
            CASE TRIM(product_name)
                WHEN 'JLG Microfinance' THEN 'Women Self-Help Group'
                WHEN 'Agri & Allied Loan' THEN 'Small & Marginal Farmer'
                WHEN 'Two-Wheeler & Small Mobility' THEN 'Salaried & Gig Worker'
                ELSE 'Small Trader & Kirana'
            END
        ) AS borrower_segment,
        ROUND(
            CASE WHEN UPPER(TRIM(amount_unit)) = 'PAISE' THEN loan_amount / 100.0 ELSE loan_amount END,
            2
        ) AS loan_amount,
        tenure_months,
        ROUND(emi_amount, 2) AS emi_amount,
        instalments_due,
        instalments_paid,
        ROUND(
            CASE WHEN UPPER(TRIM(amount_unit)) = 'PAISE' THEN outstanding_principal / 100.0 ELSE outstanding_principal END,
            2
        ) AS outstanding_principal,
        days_past_due,
        TRIM(loan_status) AS loan_status,
        TRIM(source_system) AS source_system
    FROM raw_loans r
    LEFT JOIN ref_branches b_ref
        ON LOWER(TRIM(r.branch_name)) = LOWER(b_ref.branch_name)
    WHERE loan_id IS NOT NULL
      AND TRY_STRPTIME(disbursement_date, '%Y-%m-%d') IS NOT NULL
      AND TRY_CAST(disbursement_date AS DATE) BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
      AND loan_amount IS NOT NULL AND loan_amount > 0
      AND outstanding_principal IS NOT NULL AND outstanding_principal >= 0
      AND instalments_paid <= instalments_due
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY loan_id
            ORDER BY
                CASE WHEN source_system = 'CORE_LMS' THEN 0 ELSE 1 END,
                outstanding_principal ASC
        ) AS rn
    FROM valid_candidates
)
SELECT
    loan_id,
    borrower_id,
    disbursement_date,
    branch_id,
    branch_name,
    state_name,
    product_name,
    product_category,
    interest_rate,
    borrower_segment,
    loan_amount,
    tenure_months,
    emi_amount,
    instalments_due,
    instalments_paid,
    outstanding_principal,
    days_past_due,
    loan_status,
    source_system
FROM ranked
WHERE rn = 1;
