# FinSight Raw Data Profiling Report

## 1. Dataset Dimensions
| Table          |   Row Count |   Column Count |
|----------------|-------------|----------------|
| raw_loans      |      52,218 |             20 |
| raw_repayments |     518,311 |              8 |

## 2. Duplicate Analysis
| Table          | Check                                    |   Excess Rows Found |
|----------------|------------------------------------------|---------------------|
| raw_loans      | Exact duplicate rows                     |                 120 |
| raw_loans      | Excess duplicate loan_id rows (total)    |                 155 |
| raw_repayments | Exact duplicate rows                     |                 250 |
| raw_repayments | Excess duplicate payment_id rows (total) |                 290 |

## 3. Null Values & Schema Completeness
| Table          | Column           |   Null Count |
|----------------|------------------|--------------|
| raw_loans      | loan_id          |           10 |
| raw_loans      | branch_id        |           15 |
| raw_loans      | borrower_segment |           30 |
| raw_repayments | payment_id       |           12 |
| raw_repayments | payment_channel  |           55 |

## 4. Negative, Zero & Domain Anomalies
| Table          | Anomaly Check                          |   Row Count |
|----------------|----------------------------------------|-------------|
| raw_loans      | Negative loan_amount                   |          12 |
| raw_loans      | Negative outstanding_principal         |          15 |
| raw_loans      | instalments_paid > instalments_due     |           8 |
| raw_loans      | Invalid/out-of-range disbursement_date |          18 |
| raw_repayments | Negative payment_amount                |          45 |
| raw_repayments | Zero payment_amount                    |          15 |
| raw_repayments | Invalid/out-of-range payment_date      |          24 |

## 5. Date & Branch Coverage
- **raw_loans valid date span**: `2024-01-01` to `2026-06-27` (30 months)
- **raw_repayments valid date span**: `2024-02-01` to `2026-06-30` (29 months)
- **Distinct branches (non-null)**: `24` expected, `24` observed

### Missing Branch-Month Combinations (Repayments)
| branch_id   | reporting_month   |   payment_count |
|-------------|-------------------|-----------------|
| BR-MP-03    | 2025-08           |               0 |

## 6. Amount Distributions & Unit Inconsistencies
### raw_loans Loan Amount Distribution
| unit   |   count |     min |   p25 |   median |    p75 |    max |
|--------|---------|---------|-------|----------|--------|--------|
| INR    |   52218 | -385500 | 62500 |   112500 | 205000 | 500000 |

### raw_repayments Payment Amount Distribution by Source & Unit
| source_system     | unit   |   count |        min |       p25 |    median |              p75 |              max |
|-------------------|--------|---------|------------|-----------|-----------|------------------|------------------|
| BRANCH_CASH_DESK  | INR    |  190069 | -119891    |   3746.53 |   5876.57 |  10847.7         | 420933           |
| CORE_CBS_BATCH    | INR    |  246684 |  -28632.5  |   4272.36 |   7066.38 |  12792.3         | 448435           |
| CORE_CBS_RETRY    | INR    |      31 |    1728.89 |   4547.2  |   7695.37 |  12916.9         |  22383.9         |
| CORE_CBS_RETRY    | PAISE  |       9 |  256097    | 602242    | 919402    |      1.14463e+06 |      2.99678e+06 |
| LEGACY_BATCH      | INR    |      25 |  154462    | 191868    | 210587    | 236623           | 249769           |
| UPI_GATEWAY_BATCH | PAISE  |   81493 |   74109    | 431933    | 712951    |      1.29428e+06 |      3.13494e+07 |

> **Observation on Units**: `UPI_GATEWAY_BATCH` has median payment ~100x larger than `CORE_CBS_BATCH` / `BRANCH_CASH_DESK` and is explicitly tagged `amount_unit='PAISE'`. Meanwhile `LEGACY_BATCH` shows an elevated median/max under `amount_unit='INR'` (25 subtle mislabelled paise records).

## 7. Payment Channel Distribution (Raw)
| payment_channel   |   tx_count |   pct_share |
|-------------------|------------|-------------|
| UPI               |     231559 |       44.68 |
| Cash              |     190079 |       36.67 |
| Bank Transfer     |      66565 |       12.84 |
| Debit Card        |      30053 |        5.8  |
| <NULL>            |         55 |        0.01 |

## 8. Classification of Findings
### A. Issues Deliberately Seeded & Successfully Detected
- Exact duplicate loan rows (120) and duplicate loan_id conflicts (35 non-exact PK collisions).
- Exact duplicate payment rows (250) and duplicate payment_id conflicts (40 non-exact PK collisions).
- Missing branch-month outage: `BR-MP-03` (`Jabalpur Wright Town`) has `0` repayments in `2025-08`.
- Negative/zero amounts: `12` negative loans, `15` negative outstanding balances, `45` negative payments, `15` zero payments.
- Missing values: `10` null `loan_id`, `15` null `branch_id`, `30` null `borrower_segment`, `12` null `payment_id`, `55` null `payment_channel`.
- Invalid dates: `18` invalid loan dates and `24` invalid repayment dates.
- Explicit unit mismatch: `UPI_GATEWAY_BATCH` rows stored in **paise** (`100x INR`).
- Business-rule violation: `8` loans with `instalments_paid > instalments_due`.

### B. Naturally Occurring Observations (Expected Domain Behavior)
- Repeat borrowers: `14,657` out of `30,436` unique borrowers hold more than one loan.
- Zero-DPD / closed loans (`outstanding_principal = 0`) represent fully repaid and prepaid accounts.
- Geographic & urban/rural skew: Bengaluru/Mumbai branches show ~2.5x higher UPI share than rural branches such as Varanasi Sigra or Bikaner Rural.
- Upward secular trend in loan disbursements and UPI adoption from 2024 to 2026.

### C. Seeded Issues NOT Detected by Standard Schema/Unit Rules
- **25 mislabelled paise rows in `LEGACY_BATCH`**: These 25 micro-instalment transactions were multiplied by 100 (stored in paise) while keeping `amount_unit='INR'`. Because the resulting values (e.g., ₹25,000–₹150,000) fall within plausible partial-prepayment bounds and carry `amount_unit='INR'`, standard negative/range/unit-tag checks do **not** flag them automatically. Detecting them requires an EMI-multiple anomaly detector (`payment_amount / loan_emi` vs `source_system = 'LEGACY_BATCH'`).