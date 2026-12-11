-- =============================================================================
-- Dimensional Layer: Build Conformed Star Schema Dimensions
-- =============================================================================

-- 1. dim_date: Daily calendar from 2024-01-01 to 2026-06-30
INSERT INTO dim_date (
    date_key, full_date, day, month, month_name, year_month, quarter, year
)
SELECT
    CAST(STRFTIME(d::DATE, '%Y%m%d') AS INTEGER) AS date_key,
    d::DATE AS full_date,
    EXTRACT(DAY FROM d)::INTEGER AS day,
    EXTRACT(MONTH FROM d)::INTEGER AS month,
    STRFTIME(d::DATE, '%b') AS month_name,
    STRFTIME(d::DATE, '%Y-%m') AS year_month,
    EXTRACT(QUARTER FROM d)::INTEGER AS quarter,
    EXTRACT(YEAR FROM d)::INTEGER AS year
FROM GENERATE_SERIES(DATE '2024-01-01', DATE '2026-06-30', INTERVAL 1 DAY) AS t(d);

-- 2. dim_state
INSERT INTO dim_state (state_key, state_name, region)
SELECT
    ROW_NUMBER() OVER (ORDER BY state_name) AS state_key,
    state_name,
    region
FROM ref_states;

-- 3. dim_branch
INSERT INTO dim_branch (branch_key, branch_id, branch_name, tier, state_key)
SELECT
    ROW_NUMBER() OVER (ORDER BY b.branch_id) AS branch_key,
    b.branch_id,
    b.branch_name,
    b.tier,
    s.state_key
FROM ref_branches b
INNER JOIN dim_state s ON b.state_name = s.state_name;

-- 4. dim_loan_product
INSERT INTO dim_loan_product (product_key, product_name, interest_rate, product_category)
SELECT
    ROW_NUMBER() OVER (ORDER BY product_name) AS product_key,
    product_name,
    interest_rate,
    product_category
FROM ref_products;

-- 5. dim_borrower_segment
INSERT INTO dim_borrower_segment (segment_key, segment_name)
SELECT
    ROW_NUMBER() OVER (ORDER BY segment_name) AS segment_key,
    segment_name
FROM ref_segments;
