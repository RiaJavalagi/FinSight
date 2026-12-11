# FinSight Star Schema & Data Model

## Star Schema Diagram

```mermaid
erDiagram
    dim_date ||--o{ fact_loan : "disbursement_date_key"
    dim_state ||--o{ fact_loan : "state_key"
    dim_branch ||--o{ fact_loan : "branch_key"
    dim_loan_product ||--o{ fact_loan : "product_key"
    dim_borrower_segment ||--o{ fact_loan : "segment_key"

    dim_date ||--o{ fact_repayment : "payment_date_key"
    fact_loan ||--o{ fact_repayment : "loan_key"
    dim_branch ||--o{ fact_repayment : "branch_key"
    dim_state ||--o{ fact_repayment : "state_key"
    dim_loan_product ||--o{ fact_repayment : "product_key"

    fact_loan ||--o{ fact_loan_monthly_snapshot : "loan_key"
    dim_date ||--o{ fact_loan_monthly_snapshot : "month_end_date_key"
    dim_branch ||--o{ fact_loan_monthly_snapshot : "branch_key"
    dim_state ||--o{ fact_loan_monthly_snapshot : "state_key"
    dim_loan_product ||--o{ fact_loan_monthly_snapshot : "product_key"
```

## Fact Table Grains

1. **`fact_loan`** (52,000 rows)
   - **Grain:** One row per unique valid loan (`loan_key` / `loan_id`).
   - **Measures:** `loan_amount`, `tenure_months`, `emi_amount`, `instalments_due`, `instalments_paid`, `outstanding_principal`, `days_past_due`, `loan_status`.

2. **`fact_repayment`** (517,870 rows)
   - **Grain:** One row per individual valid repayment transaction (`payment_key` / `payment_id`).
   - **Measures:** `payment_amount` (standardized to INR), `payment_channel`, `is_digital`, `source_system`.

3. **`fact_loan_monthly_snapshot`** (702,377 rows)
   - **Grain:** One row per disbursed loan per reporting month (`loan_key`, `reporting_month`) from disbursement month (`MOB = 0`) through `2026-06`.
   - **Measures:** `months_on_book`, `scheduled_due_in_month`, `collections_in_month`, `instalments_due`, `instalments_paid`, `outstanding_principal`, `days_past_due`, `overdue_amount`, `dpd_bucket`.

## Conformed Dimensions
- `dim_date` (912 rows: `2024-01-01` to `2026-06-30`)
- `dim_state` (6 states: Rajasthan, Maharashtra, Gujarat, Madhya Pradesh, Uttar Pradesh, Karnataka)
- `dim_branch` (24 branches with `tier`: Urban, Semi-Urban, Rural)
- `dim_loan_product` (5 products with `interest_rate` and `product_category`)
- `dim_borrower_segment` (4 segments)
