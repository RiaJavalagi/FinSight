-- =============================================================================
-- FinSight Financial Inclusion Analytics Warehouse - DuckDB Schema DDL
-- =============================================================================

-- RAW LAYER (exact CSV representations, preserving malformed values for audit)
CREATE TABLE IF NOT EXISTS raw_loans (
    loan_id VARCHAR,
    borrower_id VARCHAR,
    disbursement_date VARCHAR,
    branch_id VARCHAR,
    branch_name VARCHAR,
    state VARCHAR,
    product_name VARCHAR,
    product_category VARCHAR,
    interest_rate DOUBLE,
    borrower_segment VARCHAR,
    loan_amount DOUBLE,
    tenure_months INTEGER,
    emi_amount DOUBLE,
    instalments_due INTEGER,
    instalments_paid INTEGER,
    outstanding_principal DOUBLE,
    days_past_due INTEGER,
    loan_status VARCHAR,
    source_system VARCHAR,
    amount_unit VARCHAR
);

CREATE TABLE IF NOT EXISTS raw_repayments (
    payment_id VARCHAR,
    loan_id VARCHAR,
    branch_id VARCHAR,
    payment_date VARCHAR,
    payment_amount DOUBLE,
    payment_channel VARCHAR,
    source_system VARCHAR,
    amount_unit VARCHAR
);

-- AUDIT & QUARANTINE LAYER
CREATE TABLE IF NOT EXISTS audit_quarantine_loans (
    loan_id VARCHAR,
    borrower_id VARCHAR,
    disbursement_date VARCHAR,
    branch_id VARCHAR,
    branch_name VARCHAR,
    state VARCHAR,
    product_name VARCHAR,
    borrower_segment VARCHAR,
    loan_amount DOUBLE,
    outstanding_principal DOUBLE,
    instalments_due INTEGER,
    instalments_paid INTEGER,
    quarantine_reason VARCHAR,
    quarantined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_quarantine_repayments (
    payment_id VARCHAR,
    loan_id VARCHAR,
    branch_id VARCHAR,
    payment_date VARCHAR,
    payment_amount DOUBLE,
    payment_channel VARCHAR,
    source_system VARCHAR,
    amount_unit VARCHAR,
    quarantine_reason VARCHAR,
    quarantined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_missing_branch_months (
    branch_id VARCHAR,
    branch_name VARCHAR,
    state_name VARCHAR,
    reporting_month VARCHAR,
    table_name VARCHAR,
    expected_records_flag BOOLEAN,
    actual_records INTEGER,
    explanation VARCHAR,
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- DIMENSION TABLES (Star Schema)
CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,      -- YYYYMMDD
    full_date DATE UNIQUE NOT NULL,
    day INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR NOT NULL,
    year_month VARCHAR NOT NULL,       -- YYYY-MM
    quarter INTEGER NOT NULL,
    year INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_state (
    state_key INTEGER PRIMARY KEY,
    state_name VARCHAR UNIQUE NOT NULL,
    region VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_branch (
    branch_key INTEGER PRIMARY KEY,
    branch_id VARCHAR UNIQUE NOT NULL,
    branch_name VARCHAR NOT NULL,
    tier VARCHAR NOT NULL,
    state_key INTEGER NOT NULL REFERENCES dim_state(state_key)
);

CREATE TABLE IF NOT EXISTS dim_loan_product (
    product_key INTEGER PRIMARY KEY,
    product_name VARCHAR UNIQUE NOT NULL,
    interest_rate DOUBLE NOT NULL,
    product_category VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_borrower_segment (
    segment_key INTEGER PRIMARY KEY,
    segment_name VARCHAR UNIQUE NOT NULL
);

-- FACT TABLES (Star Schema)
-- Grain: One row per unique valid loan (loan_key / loan_id)
CREATE TABLE IF NOT EXISTS fact_loan (
    loan_key INTEGER PRIMARY KEY,
    loan_id VARCHAR UNIQUE NOT NULL,
    borrower_id VARCHAR NOT NULL,
    disbursement_date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    disbursement_date DATE NOT NULL,
    branch_key INTEGER NOT NULL REFERENCES dim_branch(branch_key),
    state_key INTEGER NOT NULL REFERENCES dim_state(state_key),
    product_key INTEGER NOT NULL REFERENCES dim_loan_product(product_key),
    segment_key INTEGER NOT NULL REFERENCES dim_borrower_segment(segment_key),
    loan_amount DOUBLE NOT NULL,
    tenure_months INTEGER NOT NULL,
    emi_amount DOUBLE NOT NULL,
    instalments_due INTEGER NOT NULL,
    instalments_paid INTEGER NOT NULL,
    outstanding_principal DOUBLE NOT NULL,
    days_past_due INTEGER NOT NULL,
    loan_status VARCHAR NOT NULL
);

-- Grain: One row per individual valid repayment transaction (payment_key / payment_id)
CREATE TABLE IF NOT EXISTS fact_repayment (
    payment_key INTEGER PRIMARY KEY,
    payment_id VARCHAR UNIQUE NOT NULL,
    loan_key INTEGER NOT NULL REFERENCES fact_loan(loan_key),
    loan_id VARCHAR NOT NULL,
    payment_date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    payment_date DATE NOT NULL,
    branch_key INTEGER NOT NULL REFERENCES dim_branch(branch_key),
    state_key INTEGER NOT NULL REFERENCES dim_state(state_key),
    product_key INTEGER NOT NULL REFERENCES dim_loan_product(product_key),
    segment_key INTEGER NOT NULL REFERENCES dim_borrower_segment(segment_key),
    payment_amount DOUBLE NOT NULL,
    payment_channel VARCHAR NOT NULL,
    is_digital BOOLEAN NOT NULL,
    source_system VARCHAR NOT NULL
);

-- Grain: One row per active loan per reporting month (loan_key, reporting_month)
CREATE TABLE IF NOT EXISTS fact_loan_monthly_snapshot (
    snapshot_key BIGINT PRIMARY KEY,
    loan_key INTEGER NOT NULL REFERENCES fact_loan(loan_key),
    loan_id VARCHAR NOT NULL,
    reporting_month VARCHAR NOT NULL,
    month_end_date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    branch_key INTEGER NOT NULL REFERENCES dim_branch(branch_key),
    state_key INTEGER NOT NULL REFERENCES dim_state(state_key),
    product_key INTEGER NOT NULL REFERENCES dim_loan_product(product_key),
    segment_key INTEGER NOT NULL REFERENCES dim_borrower_segment(segment_key),
    months_on_book INTEGER NOT NULL,
    scheduled_due_in_month DOUBLE NOT NULL,
    collections_in_month DOUBLE NOT NULL,
    instalments_due INTEGER NOT NULL,
    instalments_paid INTEGER NOT NULL,
    outstanding_principal DOUBLE NOT NULL,
    days_past_due INTEGER NOT NULL,
    overdue_amount DOUBLE NOT NULL,
    dpd_bucket VARCHAR NOT NULL,
    UNIQUE(loan_key, reporting_month)
);
