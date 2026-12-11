# Seeded Data-Quality Issues & Remediation Log

Every anomaly below was deterministically injected into `data/raw/raw_loans.csv` and `data/raw/raw_repayments.csv` (`RANDOM_SEED = 42`).

| ID | Table | Seeded Issue | Count | Detection Result | Cleaning / Remediation Strategy |
|---|---|---|---:|---|---|
| L1 | `raw_loans` | Exact duplicate loan rows | 120 | Detected (`DQ-03` FAIL on raw) | Deduplicated in `stg_loans.sql` via `ROW_NUMBER()` |
| L2 | `raw_loans` | Duplicate `loan_id` with stale `CORE_LMS_STALE` balance | 35 | Detected (`DQ-01` FAIL on raw) | Canonical `CORE_LMS` prioritized over `CORE_LMS_STALE` |
| L3 | `raw_loans` | Negative `loan_amount` | 12 | Detected (`DQ-05` FAIL on raw) | Quarantined to `audit_quarantine_loans` (`NON_POSITIVE_LOAN_AMOUNT`) |
| L4 | `raw_loans` | Negative `outstanding_principal` | 15 | Detected (`DQ-13` FAIL on raw) | Quarantined to `audit_quarantine_loans` (`NEGATIVE_OUTSTANDING_PRINCIPAL`) |
| L5 | `raw_loans` | Invalid/out-of-range `disbursement_date` | 18 | Detected (`DQ-07` FAIL on raw) | Quarantined to `audit_quarantine_loans` (`INVALID_DISBURSEMENT_DATE`) |
| L6 | `raw_loans` | Null `branch_id` (with valid `branch_name`) | 15 | Detected (`DQ-11` FAIL on raw) | Repaired in `stg_loans.sql` via `ref_branches` lookup |
| L7 | `raw_loans` | Null `borrower_segment` | 30 | Detected (`DQ-10` FAIL on raw) | Repaired deterministically via product-to-segment mapping |
| L8 | `raw_loans` | `instalments_paid > instalments_due` | 8 | Detected (`DQ-12` FAIL on raw) | Quarantined to `audit_quarantine_loans` (`INSTALMENTS_PAID_EXCEEDS_DUE`) |
| L9 | `raw_loans` | Null `loan_id` primary key | 10 | Detected (`DQ-16` FAIL on raw) | Quarantined to `audit_quarantine_loans` (`NULL_PRIMARY_KEY`) |
| R1 | `raw_repayments` | Missing branch-month (`BR-MP-03`, `2025-08`) | 1 branch-month | Detected (`DQ-15` FAIL on raw) | Logged in `audit_missing_branch_months`; no fake transactions fabricated |
| R2 | `raw_repayments` | Exact duplicate rows (250) + PK collisions (40) | 290 | Detected (`DQ-02`, `DQ-04` FAIL on raw) | Deduplicated in `stg_repayments.sql`, preferring non-retry source |
| R3 | `raw_repayments` | Negative (45) and zero (15) `payment_amount` | 60 | Detected (`DQ-06` FAIL on raw) | Quarantined to `audit_quarantine_repayments` (`NON_POSITIVE_PAYMENT_AMOUNT`) |
| R4 | `raw_repayments` | Invalid/out-of-range `payment_date` | 24 | Detected (`DQ-08` FAIL on raw) | Quarantined to `audit_quarantine_repayments` (`INVALID_PAYMENT_DATE`) |
| R5 | `raw_repayments` | `UPI_GATEWAY_BATCH` stored in **paise** (`100x INR`) | 81,459+ | Detected (`DQ-18` FAIL on raw) | Divided by `100.0` in `stg_repayments.sql` when `amount_unit = 'PAISE'` |
| R6 | `raw_repayments` | Null `payment_channel` (55) + Null `payment_id` (12) | 67 | Detected (`DQ-16`, `DQ-17` FAIL on raw) | Quarantined to `audit_quarantine_repayments` |
| **R7 (Missed)** | `raw_repayments` | **25 `LEGACY_BATCH` Closed-loan rows stored in paise but mislabelled `amount_unit = 'INR'`** | **25** | **Missed by automated DQ & reconciliation tests** | Values fall inside plausible INR prepayment bounds and loans are already `Closed` (`outstanding_principal = 0`), so standard unit/range/reconciliation checks pass. Requires an EMI-multiple heuristic (`payment_amount / emi_amount`) in v2. |
