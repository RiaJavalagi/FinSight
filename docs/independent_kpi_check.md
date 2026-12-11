# Independent KPI Hand Check — Portfolio at Risk 30 (PAR30)

- **KPI Name**: Portfolio at Risk > 30 Days Past Due (`PAR30`)
- **Reporting Period / As-Of Date**: `2026-06-30` (June 2026 closing snapshot)
- **Independent Source**: Direct line-by-line Python `csv.DictReader` scan over `data/raw/raw_loans.csv` (zero DuckDB, zero Pandas, zero warehouse SQL reused)

## 1. Raw Records Involved
- **Total raw CSV rows scanned**: `52,218`
- **Quarantined invalid records excluded**:
  - Null `loan_id`: `10`
  - Invalid/out-of-range `disbursement_date`: `18`
  - Non-positive `loan_amount`: `12`
  - Negative `outstanding_principal`: `15`
  - `instalments_paid > instalments_due`: `8`
- **Duplicate `loan_id` rows collapsed (preferring `CORE_LMS`)**: `155`
- **Net unique valid loans evaluated**: `52,000` (`3,338` loans with `days_past_due > 30`)

## 2. Formula
$$
\text{PAR30 (\%)} = \frac{\sum_{i \in \text{valid loans},\, \text{DPD}_i > 30} \text{Outstanding Principal}_i}{\sum_{i \in \text{valid loans}} \text{Outstanding Principal}_i} \times 100
$$

## 3. Manual Calculation vs Pipeline Result

| Metric | Independent Raw-CSV Calculation | Curated Warehouse (`fact_loan`) | Monthly View (`2026-06`) | Absolute Difference |
|---|---:|---:|---:|---:|
| Unique Valid Loans | 52,000 | 52,000 | - | 0 |
| PAR30 Numerator (DPD > 30 Principal) | ₹266,234,467.91 | ₹266,234,467.91 | ₹266,234,467.92 | ₹0.00 |
| Total Outstanding Principal (Denominator) | ₹3,326,608,314.24 | ₹3,326,608,314.24 | ₹3,326,608,314.25 | ₹0.00 |
| **PAR30 (%)** | **8.0032%** | **8.0032%** | **8.00%** | **0.0000 pp** |

## 4. Reconciliation Conclusion
- **Difference between independent raw calculation and curated warehouse (`fact_loan`)**: **`0.0000` percentage points (`₹0.00` numerator diff, `₹0.00` denominator diff)**.
- The curated dashboard view (`vw_portfolio_kpis_monthly` rounded to 2 decimal places) displays `8.00%`, matching the 4-decimal independent check (`8.0032%`) within standard 2-decimal rounding.
