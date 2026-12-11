# FinSight — Financial Inclusion Analytics Warehouse

**Tagline:** *Financial Inclusion. Measurable Intelligence.*

FinSight is an end-to-end financial inclusion analytics warehouse and executive BI platform designed for Small Finance Bank leadership (modeled on AU Small Finance Bank's multi-state lending and digital collections footprint).

## Architecture Overview

```
RAW (CSV) ──▶ STAGING (DuckDB SQL) ──▶ VALIDATION (24 DQ/Rec Tests) ──▶ STAR SCHEMA (DuckDB) ──▶ STREAMLIT DASHBOARD
```

- **Synthetic Data Generation** (`etl/generate_data.py`): 52,000 base loans + 517,870 base repayments across 6 Indian states, 24 branches, 5 loan products, and 30 months (`2024-01` to `2026-06`), with deliberate data-quality issues seeded.
- **Database & Profiling** (`database/load_data.py`, `database/profile_data.py`): Loads raw CSVs into DuckDB without silent drops and generates `docs/profiling_report.md`.
- **Staging & Quarantine** (`etl/clean_data.py`, `sql/staging/`): Deduplicates, repairs missing `branch_id` / `borrower_segment`, converts `PAISE` to `INR`, and quarantines invalid records into `audit_quarantine_*`.
- **Dimensional Star Schema** (`etl/transform.py`, `sql/dimensions/`, `sql/facts/`): 5 conformed dimensions (`dim_date`, `dim_state`, `dim_branch`, `dim_loan_product`, `dim_borrower_segment`) and 3 fact tables (`fact_loan`, `fact_repayment`, `fact_loan_monthly_snapshot`).
- **Automated Testing** (`tests/`, `scripts/generate_test_report.py`): 24 quality, reconciliation, and KPI checks (40 pytest cases) comparing Raw vs Curated layers.
- **Interactive Dashboard** (`dashboard/app.py`): 5-page executive Streamlit application with `#101828` deep-navy sidebar, Indian currency (`₹`) formatting, and **Digital Adoption Intelligence**.

## Setup & Execution

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the complete end-to-end pipeline from scratch**:
   ```bash
   python -m scripts.run_pipeline
   ```

3. **Launch the FinSight Dashboard**:
   ```bash
   streamlit run dashboard/app.py
   ```
