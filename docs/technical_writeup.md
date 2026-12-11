# FinSight Technical Writeup

## 1. Seeded Issues Detected vs Missed
- **Detected (16/17 raw-layer checks failed as expected):** Exact duplicates, PK collisions, negative/zero amounts, malformed/future dates, null primary keys, null channels/segments/branches, `instalments_paid > instalments_due`, `BR-MP-03` (`2025-08`) missing repayment batch, and `UPI_GATEWAY_BATCH` paise unit scaling.
- **Missed (`R7`):** 25 `LEGACY_BATCH` rows on `Closed` loans were stored in paise (`100x INR`) while mislabelled `amount_unit='INR'`. Because their magnitudes fell within plausible prepayment bounds and the loans already had `outstanding_principal = 0`, both `DQ-18` and `REC-23` passed. Future v2 hardening should add an EMI-multiple anomaly check (`payment_amount / emi_amount > 15` for non-foreclosure rows).

## 2. Fact-Table Grain Decisions
- `fact_loan`: 1 row per unique valid loan (`loan_key`).
- `fact_repayment`: 1 row per unique valid repayment (`payment_key`), standardized to INR.
- `fact_loan_monthly_snapshot`: 1 row per loan per reporting month (`loan_key`, `reporting_month`) from `MOB = 0` through `2026-06`. Keeping every cohort loan through `2026-06` eliminates survivorship bias in vintage curves and guarantees 100% branch-month portfolio coverage even when `BR-MP-03` had a `2025-08` repayment extract outage.

## 3. Data Cleaning Decisions
- **Quarantine over silent drop:** All 63 invalid loan rows and 151 invalid repayment rows are routed to `audit_quarantine_loans` and `audit_quarantine_repayments` with explicit reason codes, enabling 100% row-count reconciliation (`REC-22`).
- **Deterministic repair:** 15 null `branch_id` rows were repaired via `branch_name` lookup; 30 null `borrower_segment` rows were mapped via product-to-segment defaults.

## 4. Independent KPI Hand Check
- Verified **PAR30 as of `2026-06-30`** directly from `data/raw/raw_loans.csv` using Python's `csv.DictReader` (zero DuckDB/SQL):
  - Independent Raw-CSV PAR30: **`8.0032%`** (`₹266,234,467.91 / ₹3,326,608,314.24`)
  - Curated Warehouse (`fact_loan`) PAR30: **`8.0032%`** (`₹266,234,467.91 / ₹3,326,608,314.24`)
  - **Difference:** **`0.0000` percentage points (`₹0.00`)**.
