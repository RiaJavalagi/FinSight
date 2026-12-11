-- =============================================================================
-- Staging Layer: Clean, deduplicate, convert units, and quarantine raw_repayments
-- =============================================================================

DELETE FROM audit_quarantine_repayments;

-- 1. Quarantine invalid repayment records
INSERT INTO audit_quarantine_repayments (
    payment_id, loan_id, branch_id, payment_date, payment_amount,
    payment_channel, source_system, amount_unit, quarantine_reason
)
SELECT
    r.payment_id,
    r.loan_id,
    r.branch_id,
    r.payment_date,
    r.payment_amount,
    r.payment_channel,
    r.source_system,
    r.amount_unit,
    CASE
        WHEN r.payment_id IS NULL THEN 'NULL_PRIMARY_KEY'
        WHEN r.loan_id IS NULL THEN 'NULL_LOAN_ID'
        WHEN l.loan_id IS NULL THEN 'ORPHAN_LOAN_REFERENCE'
        WHEN TRY_STRPTIME(r.payment_date, '%Y-%m-%d') IS NULL
             OR TRY_CAST(r.payment_date AS DATE) NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
            THEN 'INVALID_PAYMENT_DATE'
        WHEN r.payment_amount IS NULL OR r.payment_amount <= 0 THEN 'NON_POSITIVE_PAYMENT_AMOUNT'
        WHEN r.payment_channel IS NULL
             OR TRIM(r.payment_channel) NOT IN ('UPI', 'Cash', 'Bank Transfer', 'Debit Card')
            THEN 'INVALID_OR_NULL_CHANNEL'
        ELSE 'OTHER_VALIDATION_ERROR'
    END AS quarantine_reason
FROM raw_repayments r
LEFT JOIN stg_loans l ON TRIM(r.loan_id) = l.loan_id
WHERE r.payment_id IS NULL
   OR r.loan_id IS NULL
   OR l.loan_id IS NULL
   OR TRY_STRPTIME(r.payment_date, '%Y-%m-%d') IS NULL
   OR TRY_CAST(r.payment_date AS DATE) NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
   OR r.payment_amount IS NULL OR r.payment_amount <= 0
   OR r.payment_channel IS NULL
   OR TRIM(r.payment_channel) NOT IN ('UPI', 'Cash', 'Bank Transfer', 'Debit Card');

-- 2. Build deduplicated, unit-standardized stg_repayments
CREATE OR REPLACE TABLE stg_repayments AS
WITH valid_candidates AS (
    SELECT
        TRIM(r.payment_id) AS payment_id,
        TRIM(r.loan_id) AS loan_id,
        COALESCE(TRIM(r.branch_id), l.branch_id) AS branch_id,
        TRY_CAST(r.payment_date AS DATE) AS payment_date,
        ROUND(
            CASE
                WHEN UPPER(TRIM(r.amount_unit)) = 'PAISE' THEN r.payment_amount / 100.0
                ELSE r.payment_amount
            END,
            2
        ) AS payment_amount,
        TRIM(r.payment_channel) AS payment_channel,
        CASE
            WHEN TRIM(r.payment_channel) IN ('UPI', 'Bank Transfer', 'Debit Card') THEN TRUE
            ELSE FALSE
        END AS is_digital,
        TRIM(r.source_system) AS source_system,
        UPPER(TRIM(r.amount_unit)) AS original_amount_unit
    FROM raw_repayments r
    INNER JOIN stg_loans l ON TRIM(r.loan_id) = l.loan_id
    WHERE r.payment_id IS NOT NULL
      AND r.loan_id IS NOT NULL
      AND TRY_STRPTIME(r.payment_date, '%Y-%m-%d') IS NOT NULL
      AND TRY_CAST(r.payment_date AS DATE) BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
      AND r.payment_amount IS NOT NULL AND r.payment_amount > 0
      AND r.payment_channel IS NOT NULL
      AND TRIM(r.payment_channel) IN ('UPI', 'Cash', 'Bank Transfer', 'Debit Card')
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY payment_id
            ORDER BY
                CASE WHEN source_system = 'CORE_CBS_RETRY' THEN 1 ELSE 0 END,
                payment_amount ASC
        ) AS rn
    FROM valid_candidates
)
SELECT
    payment_id,
    loan_id,
    branch_id,
    payment_date,
    payment_amount,
    payment_channel,
    is_digital,
    source_system,
    original_amount_unit
FROM ranked
WHERE rn = 1;
