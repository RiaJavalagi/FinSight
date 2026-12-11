"""24 structured quality, reconciliation, and KPI checks executable on Raw & Curated layers."""

from dataclasses import dataclass
from typing import Callable
import duckdb

from database.load_data import get_connection
from etl.config import BRANCHES, DB_PATH, VALID_CHANNELS


@dataclass
class CheckSpec:
    test_id: str
    test_name: str
    category: str
    description: str
    expected_result: str
    associated_seeded_issue: str
    raw_fn: Callable[[duckdb.DuckDBPyConnection], tuple[bool, str]] | None
    curated_fn: Callable[[duckdb.DuckDBPyConnection], tuple[bool, str]]


def _build_checks() -> list[CheckSpec]:
    checks: list[CheckSpec] = []

    # 1. Unique loan IDs
    checks.append(CheckSpec(
        "DQ-01", "Unique Loan IDs", "Data Quality",
        "No duplicate loan_id values exist.", "0 duplicate loan_id excess rows",
        "L1/L2: 120 exact dup rows + 35 PK collision rows",
        lambda c: (lambda n: (n == 0, f"{n} excess duplicate loan_ids"))(
            c.execute("SELECT COALESCE(SUM(cnt-1),0) FROM (SELECT loan_id, COUNT(*) cnt FROM raw_loans WHERE loan_id IS NOT NULL GROUP BY 1 HAVING COUNT(*)>1)").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} excess duplicate loan_ids"))(
            c.execute("SELECT COUNT(*) - COUNT(DISTINCT loan_id) FROM fact_loan").fetchone()[0]
        ),
    ))

    # 2. Unique payment IDs
    checks.append(CheckSpec(
        "DQ-02", "Unique Payment IDs", "Data Quality",
        "No duplicate payment_id values exist.", "0 duplicate payment_id excess rows",
        "R1/R2: 250 exact dup rows + 40 PK collision rows",
        lambda c: (lambda n: (n == 0, f"{n} excess duplicate payment_ids"))(
            c.execute("SELECT COALESCE(SUM(cnt-1),0) FROM (SELECT payment_id, COUNT(*) cnt FROM raw_repayments WHERE payment_id IS NOT NULL GROUP BY 1 HAVING COUNT(*)>1)").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} excess duplicate payment_ids"))(
            c.execute("SELECT COUNT(*) - COUNT(DISTINCT payment_id) FROM fact_repayment").fetchone()[0]
        ),
    ))

    # 3. No duplicate complete loan rows
    checks.append(CheckSpec(
        "DQ-03", "No Duplicate Complete Loan Rows", "Data Quality",
        "No identical full rows exist in loan table.", "0 exact duplicate rows",
        "L1: 120 exact duplicate loan rows",
        lambda c: (lambda n: (n == 0, f"{n} exact duplicate rows"))(
            c.execute("SELECT COALESCE(SUM(cnt-1),0) FROM (SELECT COLUMNS(*), COUNT(*) cnt FROM raw_loans GROUP BY ALL HAVING COUNT(*)>1)").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} exact duplicate rows"))(
            c.execute("SELECT COALESCE(SUM(cnt-1),0) FROM (SELECT loan_id, borrower_id, disbursement_date, loan_amount, COUNT(*) cnt FROM fact_loan GROUP BY ALL HAVING COUNT(*)>1)").fetchone()[0]
        ),
    ))

    # 4. No duplicate complete payment rows
    checks.append(CheckSpec(
        "DQ-04", "No Duplicate Complete Payment Rows", "Data Quality",
        "No identical full rows exist in repayment table.", "0 exact duplicate rows",
        "R1: 250 exact duplicate payment rows",
        lambda c: (lambda n: (n == 0, f"{n} exact duplicate rows"))(
            c.execute("SELECT COALESCE(SUM(cnt-1),0) FROM (SELECT COLUMNS(*), COUNT(*) cnt FROM raw_repayments GROUP BY ALL HAVING COUNT(*)>1)").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} exact duplicate rows"))(
            c.execute("SELECT COALESCE(SUM(cnt-1),0) FROM (SELECT payment_id, loan_id, payment_date, payment_amount, COUNT(*) cnt FROM fact_repayment GROUP BY ALL HAVING COUNT(*)>1)").fetchone()[0]
        ),
    ))

    # 5. No negative loan amounts
    checks.append(CheckSpec(
        "DQ-05", "No Negative Loan Amounts", "Data Quality",
        "All loan_amount values are strictly > 0.", "0 rows with loan_amount <= 0",
        "L3: 12 negative loan_amount rows",
        lambda c: (lambda n: (n == 0, f"{n} rows <= 0"))(
            c.execute("SELECT COUNT(*) FROM raw_loans WHERE loan_amount IS NULL OR loan_amount <= 0").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} rows <= 0"))(
            c.execute("SELECT COUNT(*) FROM fact_loan WHERE loan_amount <= 0").fetchone()[0]
        ),
    ))

    # 6. No negative repayment amounts
    checks.append(CheckSpec(
        "DQ-06", "No Negative or Zero Repayment Amounts", "Data Quality",
        "All payment_amount values are strictly > 0.", "0 rows with payment_amount <= 0",
        "R3: 45 negative + 15 zero payment_amount rows",
        lambda c: (lambda n: (n == 0, f"{n} rows <= 0"))(
            c.execute("SELECT COUNT(*) FROM raw_repayments WHERE payment_amount IS NULL OR payment_amount <= 0").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} rows <= 0"))(
            c.execute("SELECT COUNT(*) FROM fact_repayment WHERE payment_amount <= 0").fetchone()[0]
        ),
    ))

    # 7. Valid disbursement dates
    checks.append(CheckSpec(
        "DQ-07", "Valid Disbursement Dates", "Data Quality",
        "Disbursement dates parse cleanly and fall within 2024-01-01 to 2026-06-30.",
        "0 invalid disbursement dates",
        "L5: 18 malformed/out-of-range disbursement dates",
        lambda c: (lambda n: (n == 0, f"{n} invalid dates"))(
            c.execute("SELECT COUNT(*) FROM raw_loans WHERE TRY_STRPTIME(disbursement_date, '%Y-%m-%d') IS NULL OR TRY_CAST(disbursement_date AS DATE) NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} invalid dates"))(
            c.execute("SELECT COUNT(*) FROM fact_loan WHERE disbursement_date IS NULL OR disbursement_date NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'").fetchone()[0]
        ),
    ))

    # 8. Valid repayment dates
    checks.append(CheckSpec(
        "DQ-08", "Valid Repayment Dates", "Data Quality",
        "Payment dates parse cleanly and fall within 2024-01-01 to 2026-06-30.",
        "0 invalid payment dates",
        "R4: 24 malformed/out-of-range payment dates",
        lambda c: (lambda n: (n == 0, f"{n} invalid dates"))(
            c.execute("SELECT COUNT(*) FROM raw_repayments WHERE TRY_STRPTIME(payment_date, '%Y-%m-%d') IS NULL OR TRY_CAST(payment_date AS DATE) NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} invalid dates"))(
            c.execute("SELECT COUNT(*) FROM fact_repayment WHERE payment_date IS NULL OR payment_date NOT BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'").fetchone()[0]
        ),
    ))

    # 9. Valid loan product references
    checks.append(CheckSpec(
        "DQ-09", "Valid Loan Product References", "Referential Integrity",
        "Every loan maps to a valid dim_loan_product row.",
        "0 invalid product references",
        "Schema validation",
        lambda c: (lambda n: (n == 0, f"{n} invalid product names"))(
            c.execute("SELECT COUNT(*) FROM raw_loans r LEFT JOIN dim_loan_product d ON TRIM(r.product_name)=d.product_name WHERE d.product_key IS NULL").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} unjoined product keys"))(
            c.execute("SELECT COUNT(*) FROM fact_loan f LEFT JOIN dim_loan_product d ON f.product_key=d.product_key WHERE d.product_key IS NULL").fetchone()[0]
        ),
    ))

    # 10. Valid borrower segment references
    checks.append(CheckSpec(
        "DQ-10", "Valid Borrower Segment References", "Referential Integrity",
        "Every loan maps to a valid non-null dim_borrower_segment row.",
        "0 null/invalid segment references",
        "L7: 30 null borrower_segment values repaired in staging",
        lambda c: (lambda n: (n == 0, f"{n} null/unmatched segments"))(
            c.execute("SELECT COUNT(*) FROM raw_loans r LEFT JOIN dim_borrower_segment d ON TRIM(r.borrower_segment)=d.segment_name WHERE d.segment_key IS NULL").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} unjoined segment keys"))(
            c.execute("SELECT COUNT(*) FROM fact_loan f LEFT JOIN dim_borrower_segment d ON f.segment_key=d.segment_key WHERE d.segment_key IS NULL").fetchone()[0]
        ),
    ))

    # 11. Every fact row joins to all dimensions
    checks.append(CheckSpec(
        "DQ-11", "Complete Star-Schema Dimension Joins", "Referential Integrity",
        "Every row in fact_loan, fact_repayment, and fact_loan_monthly_snapshot joins to all required dimensions.",
        "0 orphan fact rows across all 3 fact tables",
        "L6: 15 null branch_id repaired via branch_name lookup",
        lambda c: (lambda n: (n == 0, f"{n} raw loans missing valid branch_id"))(
            c.execute("SELECT COUNT(*) FROM raw_loans r LEFT JOIN dim_branch b ON TRIM(r.branch_id)=b.branch_id WHERE b.branch_key IS NULL").fetchone()[0]
        ),
        lambda c: (lambda n1, n2, n3: (n1 + n2 + n3 == 0, f"orphans: loan={n1}, rep={n2}, snap={n3}"))(
            c.execute("SELECT COUNT(*) FROM fact_loan f LEFT JOIN dim_date d ON f.disbursement_date_key=d.date_key LEFT JOIN dim_branch b ON f.branch_key=b.branch_key LEFT JOIN dim_state s ON f.state_key=s.state_key LEFT JOIN dim_loan_product p ON f.product_key=p.product_key LEFT JOIN dim_borrower_segment seg ON f.segment_key=seg.segment_key WHERE d.date_key IS NULL OR b.branch_key IS NULL OR s.state_key IS NULL OR p.product_key IS NULL OR seg.segment_key IS NULL").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_repayment f LEFT JOIN fact_loan fl ON f.loan_key=fl.loan_key LEFT JOIN dim_date d ON f.payment_date_key=d.date_key LEFT JOIN dim_branch b ON f.branch_key=b.branch_key WHERE fl.loan_key IS NULL OR d.date_key IS NULL OR b.branch_key IS NULL").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_loan_monthly_snapshot s LEFT JOIN fact_loan fl ON s.loan_key=fl.loan_key LEFT JOIN dim_date d ON s.month_end_date_key=d.date_key LEFT JOIN dim_branch b ON s.branch_key=b.branch_key WHERE fl.loan_key IS NULL OR d.date_key IS NULL OR b.branch_key IS NULL").fetchone()[0],
        ),
    ))

    # 12. Instalments paid do not exceed instalments due
    checks.append(CheckSpec(
        "DQ-12", "Instalments Paid <= Instalments Due", "Business Rule",
        "instalments_paid must never exceed instalments_due.",
        "0 violations",
        "L8: 8 loans with instalments_paid > instalments_due",
        lambda c: (lambda n: (n == 0, f"{n} violations"))(
            c.execute("SELECT COUNT(*) FROM raw_loans WHERE instalments_paid > instalments_due").fetchone()[0]
        ),
        lambda c: (lambda n1, n2: (n1 + n2 == 0, f"fact_loan={n1}, snapshot={n2}"))(
            c.execute("SELECT COUNT(*) FROM fact_loan WHERE instalments_paid > instalments_due").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_loan_monthly_snapshot WHERE instalments_paid > instalments_due").fetchone()[0],
        ),
    ))

    # 13. Outstanding principal is non-negative
    checks.append(CheckSpec(
        "DQ-13", "Non-Negative Outstanding Principal", "Business Rule",
        "outstanding_principal >= 0 across loans and monthly snapshots.",
        "0 negative balances",
        "L4: 15 negative outstanding_principal rows",
        lambda c: (lambda n: (n == 0, f"{n} negative rows"))(
            c.execute("SELECT COUNT(*) FROM raw_loans WHERE outstanding_principal < 0").fetchone()[0]
        ),
        lambda c: (lambda n1, n2: (n1 + n2 == 0, f"fact_loan={n1}, snapshot={n2}"))(
            c.execute("SELECT COUNT(*) FROM fact_loan WHERE outstanding_principal < 0").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_loan_monthly_snapshot WHERE outstanding_principal < 0").fetchone()[0],
        ),
    ))

    # 14. Payment amounts reconcile with transaction totals
    checks.append(CheckSpec(
        "REC-14", "Payment Amounts Reconcile Across Layers", "Reconciliation",
        "Total collections in fact_repayment equal stg_repayments and fact_loan_monthly_snapshot.",
        "Diff <= INR 0.01 across stg, fact_repayment, and snapshot",
        "R1/R2/R5 unit & dedup consistency",
        None,
        lambda c: (lambda vals: (
            max(vals) - min(vals) <= 0.01,
            f"stg={vals[0]:,.2f}, fact_rep={vals[1]:,.2f}, snap={vals[2]:,.2f}, max_diff={max(vals)-min(vals):.4f}",
        ))(
            c.execute("""
                SELECT
                    (SELECT ROUND(SUM(payment_amount), 2) FROM stg_repayments),
                    (SELECT ROUND(SUM(payment_amount), 2) FROM fact_repayment),
                    (SELECT ROUND(SUM(collections_in_month), 2) FROM fact_loan_monthly_snapshot)
            """).fetchone()
        ),
    ))

    # 15. No unexplained missing branch-month records
    checks.append(CheckSpec(
        "DQ-15", "No Unexplained Missing Branch-Month Records", "Completeness",
        "All 24x29 branch-month repayment slots either contain data or are explicitly logged in audit_missing_branch_months; snapshot covers 100% of branch-months.",
        "0 unexplained missing branch-month gaps",
        "R1: BR-MP-03 missing all repayments in 2025-08",
        lambda c: (lambda n: (n == 0, f"{n} unexplained missing branch-month(s) in raw_repayments"))(
            c.execute("""
                WITH b AS (SELECT DISTINCT branch_id FROM raw_loans WHERE branch_id IS NOT NULL),
                     m AS (SELECT DISTINCT STRFTIME(TRY_CAST(payment_date AS DATE), '%Y-%m') ym FROM raw_repayments WHERE TRY_STRPTIME(payment_date, '%Y-%m-%d') IS NOT NULL AND TRY_CAST(payment_date AS DATE) BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'),
                     obs AS (SELECT branch_id, STRFTIME(TRY_CAST(payment_date AS DATE), '%Y-%m') ym, COUNT(*) cnt FROM raw_repayments WHERE branch_id IS NOT NULL AND TRY_STRPTIME(payment_date, '%Y-%m-%d') IS NOT NULL GROUP BY 1,2)
                SELECT COUNT(*) FROM b CROSS JOIN m LEFT JOIN obs ON b.branch_id=obs.branch_id AND m.ym=obs.ym WHERE COALESCE(obs.cnt,0)=0
            """).fetchone()[0]
        ),
        lambda c: (lambda unexp, snap_bm: (unexp == 0 and snap_bm == 24 * 30, f"unexplained_rep_gaps={unexp}, snapshot_branch_months={snap_bm}/720"))(
            c.execute("""
                WITH am AS (SELECT DISTINCT d.year_month ym FROM fact_repayment fr INNER JOIN dim_date d ON fr.payment_date_key=d.date_key),
                     exp AS (SELECT b.branch_key, b.branch_id, am.ym FROM dim_branch b CROSS JOIN am),
                     obs AS (SELECT fr.branch_key, d.year_month ym, COUNT(*) cnt FROM fact_repayment fr INNER JOIN dim_date d ON fr.payment_date_key=d.date_key GROUP BY 1,2),
                     gaps AS (SELECT exp.branch_id, exp.ym FROM exp LEFT JOIN obs ON exp.branch_key=obs.branch_key AND exp.ym=obs.ym WHERE COALESCE(obs.cnt,0)=0)
                SELECT COUNT(*) FROM gaps g LEFT JOIN audit_missing_branch_months a ON g.branch_id=a.branch_id AND g.ym=a.reporting_month
                WHERE a.branch_id IS NULL OR a.explanation LIKE 'Unexplained%'
            """).fetchone()[0],
            c.execute("SELECT COUNT(DISTINCT (branch_key || '-' || reporting_month)) FROM fact_loan_monthly_snapshot").fetchone()[0],
        ),
    ))

    # 16. No null primary keys
    checks.append(CheckSpec(
        "DQ-16", "No Null Primary Keys", "Data Quality",
        "Primary keys in loans and repayments are never NULL.",
        "0 null primary keys",
        "L9: 10 null loan_id + R5: 12 null payment_id",
        lambda c: (lambda n1, n2: (n1 + n2 == 0, f"raw_loans_null_pk={n1}, raw_rep_null_pk={n2}"))(
            c.execute("SELECT COUNT(*) FROM raw_loans WHERE loan_id IS NULL").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM raw_repayments WHERE payment_id IS NULL").fetchone()[0],
        ),
        lambda c: (lambda n1, n2, n3: (n1 + n2 + n3 == 0, f"loan={n1}, rep={n2}, snap={n3}"))(
            c.execute("SELECT COUNT(*) FROM fact_loan WHERE loan_key IS NULL OR loan_id IS NULL").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_repayment WHERE payment_key IS NULL OR payment_id IS NULL").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_loan_monthly_snapshot WHERE snapshot_key IS NULL").fetchone()[0],
        ),
    ))

    # 17. Valid payment channels
    checks.append(CheckSpec(
        "DQ-17", "Valid Payment Channels", "Domain Integrity",
        "All payment_channel values belong to {UPI, Cash, Bank Transfer, Debit Card}.",
        "0 null or invalid payment channels",
        "R5: 55 null payment_channel records",
        lambda c: (lambda n: (n == 0, f"{n} null/invalid channels"))(
            c.execute("SELECT COUNT(*) FROM raw_repayments WHERE payment_channel IS NULL OR TRIM(payment_channel) NOT IN ('UPI', 'Cash', 'Bank Transfer', 'Debit Card')").fetchone()[0]
        ),
        lambda c: (lambda n: (n == 0, f"{n} invalid channels"))(
            c.execute("SELECT COUNT(*) FROM fact_repayment WHERE payment_channel IS NULL OR payment_channel NOT IN ('UPI', 'Cash', 'Bank Transfer', 'Debit Card')").fetchone()[0]
        ),
    ))

    # 18. Correct rupees/paise conversion
    checks.append(CheckSpec(
        "DQ-18", "Correct Rupees/Paise Unit Conversion", "Unit Standardization",
        "UPI_GATEWAY_BATCH median payment matches INR EMI scale (~0.01x raw paise median).",
        "Median between INR 2,000 and INR 20,000 post-cleaning",
        "R5: 81,459+ UPI_GATEWAY_BATCH rows stored in paise",
        lambda c: (lambda med: (2000 <= med <= 20000, f"raw UPI_GATEWAY_BATCH median={med:,.2f} (paise scale!)"))(
            c.execute("SELECT MEDIAN(payment_amount) FROM raw_repayments WHERE source_system='UPI_GATEWAY_BATCH'").fetchone()[0]
        ),
        lambda c: (lambda med, ratio: (2000 <= med <= 20000 and abs(ratio - 0.01) < 0.0005, f"curated median=INR {med:,.2f}, ratio_vs_raw={ratio:.4f}"))(
            c.execute("SELECT MEDIAN(payment_amount) FROM fact_repayment WHERE source_system='UPI_GATEWAY_BATCH'").fetchone()[0],
            c.execute("SELECT (SELECT MEDIAN(payment_amount) FROM fact_repayment WHERE source_system='UPI_GATEWAY_BATCH') / (SELECT MEDIAN(payment_amount) FROM raw_repayments WHERE source_system='UPI_GATEWAY_BATCH')").fetchone()[0],
        ),
    ))

    # 19. PAR30 >= PAR90
    checks.append(CheckSpec(
        "KPI-19", "PAR30 >= PAR90 Invariant", "Financial KPI",
        "Portfolio at Risk >30 DPD must always be >= Portfolio at Risk >90 DPD across all months.",
        "0 months violating PAR30 >= PAR90",
        "Logical hierarchy of delinquency buckets",
        None,
        lambda c: (lambda bad, cur: (bad == 0 and cur[0] >= cur[1], f"violating_months={bad}, latest_PAR30={cur[0]}%, latest_PAR90={cur[1]}%"))(
            c.execute("SELECT COUNT(*) FROM vw_portfolio_kpis_monthly WHERE par30_pct < par90_pct").fetchone()[0],
            c.execute("SELECT par30_pct, par90_pct FROM vw_portfolio_kpis_monthly ORDER BY reporting_month DESC LIMIT 1").fetchone(),
        ),
    ))

    # 20. Digital and cash collections reconcile with total collections
    checks.append(CheckSpec(
        "REC-20", "Digital + Cash Reconcile with Total Collections", "Reconciliation",
        "Sum of Digital (UPI, Bank Transfer, Debit Card) + Cash collections equals total collections in value and count.",
        "Value diff <= INR 0.01 and count diff == 0",
        "Digital classification completeness",
        lambda c: (lambda diff: (diff == 0, f"{diff} uncategorized raw rows (null channel)"))(
            c.execute("SELECT COUNT(*) - SUM(CASE WHEN payment_channel IN ('UPI','Bank Transfer','Debit Card','Cash') THEN 1 ELSE 0 END) FROM raw_repayments").fetchone()[0]
        ),
        lambda c: (lambda dig, cash, tot, d_cnt, c_cnt, t_cnt: (
            abs((dig + cash) - tot) <= 0.01 and (d_cnt + c_cnt) == t_cnt,
            f"digital={dig:,.2f} + cash={cash:,.2f} vs total={tot:,.2f}, cnt_diff={(d_cnt+c_cnt)-t_cnt}",
        ))(
            *c.execute("""
                SELECT
                    ROUND(SUM(CASE WHEN is_digital THEN payment_amount ELSE 0 END), 2),
                    ROUND(SUM(CASE WHEN NOT is_digital THEN payment_amount ELSE 0 END), 2),
                    ROUND(SUM(payment_amount), 2),
                    SUM(CASE WHEN is_digital THEN 1 ELSE 0 END),
                    SUM(CASE WHEN NOT is_digital THEN 1 ELSE 0 END),
                    COUNT(*)
                FROM fact_repayment
            """).fetchone()
        ),
    ))

    # 21. No duplicate fact-table grain
    checks.append(CheckSpec(
        "DQ-21", "No Duplicate Fact-Table Grain", "Dimensional Model",
        "Verify exact grain uniqueness on fact_loan(loan_id), fact_repayment(payment_id), and fact_loan_monthly_snapshot(loan_key, reporting_month).",
        "0 grain violations across all 3 fact tables",
        "Grain enforcement",
        None,
        lambda c: (lambda g1, g2, g3: (g1 + g2 + g3 == 0, f"dups: loan={g1}, rep={g2}, snap={g3}"))(
            c.execute("SELECT COUNT(*) FROM (SELECT loan_id FROM fact_loan GROUP BY 1 HAVING COUNT(*)>1)").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM (SELECT payment_id FROM fact_repayment GROUP BY 1 HAVING COUNT(*)>1)").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM (SELECT loan_key, reporting_month FROM fact_loan_monthly_snapshot GROUP BY 1,2 HAVING COUNT(*)>1)").fetchone()[0],
        ),
    ))

    # 22. Loan & repayment counts reconcile between raw and curated layers
    checks.append(CheckSpec(
        "REC-22", "Row Count Reconciliation (Raw -> Quarantine + Dedup + Curated)", "Reconciliation",
        "Every raw loan and raw repayment row is accounted for across curated, quarantined, and deduplicated layers.",
        "Raw total == Curated + Quarantined + Deduplicated excess (0 unexplained)",
        "End-to-end pipeline auditability",
        None,
        lambda c: (lambda raw_l, cur_l, q_l, dup_l, raw_r, cur_r, q_r, dup_r: (
            (raw_l - q_l - dup_l) == cur_l and (raw_r - q_r - dup_r) == cur_r,
            f"loans: raw={raw_l}, cur={cur_l}, quar={q_l}, dup_removed={dup_l}; reps: raw={raw_r}, cur={cur_r}, quar={q_r}, dup_removed={dup_r}",
        ))(
            c.execute("SELECT COUNT(*) FROM raw_loans").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_loan").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM audit_quarantine_loans").fetchone()[0],
            c.execute("""
                SELECT COALESCE(SUM(cnt - 1), 0) FROM (
                    SELECT loan_id, COUNT(*) cnt FROM raw_loans
                    WHERE loan_id IS NOT NULL
                      AND TRY_STRPTIME(disbursement_date, '%Y-%m-%d') IS NOT NULL
                      AND TRY_CAST(disbursement_date AS DATE) BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
                      AND loan_amount > 0 AND outstanding_principal >= 0 AND instalments_paid <= instalments_due
                    GROUP BY loan_id HAVING COUNT(*) > 1
                )
            """).fetchone()[0],
            c.execute("SELECT COUNT(*) FROM raw_repayments").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM fact_repayment").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM audit_quarantine_repayments").fetchone()[0],
            c.execute("""
                SELECT COALESCE(SUM(cnt - 1), 0) FROM (
                    SELECT r.payment_id, COUNT(*) cnt FROM raw_repayments r
                    INNER JOIN stg_loans l ON TRIM(r.loan_id) = l.loan_id
                    WHERE r.payment_id IS NOT NULL
                      AND TRY_STRPTIME(r.payment_date, '%Y-%m-%d') IS NOT NULL
                      AND TRY_CAST(r.payment_date AS DATE) BETWEEN DATE '2024-01-01' AND DATE '2026-06-30'
                      AND r.payment_amount > 0
                      AND TRIM(r.payment_channel) IN ('UPI', 'Cash', 'Bank Transfer', 'Debit Card')
                    GROUP BY r.payment_id HAVING COUNT(*) > 1
                )
            """).fetchone()[0],
        ),
    ))

    # 23. Fact loan vs latest monthly snapshot reconciliation
    checks.append(CheckSpec(
        "REC-23", "fact_loan Matches Latest Monthly Snapshot (2026-06)", "Reconciliation",
        "Sum of outstanding_principal and loan count in fact_loan equals 2026-06 snapshot.",
        "Count diff == 0 and principal diff <= INR 1.00",
        "Snapshot consistency check",
        None,
        lambda c: (lambda c1, p1, c2, p2: (c1 == c2 and abs(p1 - p2) <= 1.0, f"fact_loan({c1}, {p1:,.2f}) vs snap_2026_06({c2}, {p2:,.2f}), diff={abs(p1-p2):.2f}"))(
            *c.execute("""
                SELECT
                    (SELECT COUNT(*) FROM fact_loan),
                    (SELECT ROUND(SUM(outstanding_principal), 2) FROM fact_loan),
                    (SELECT COUNT(*) FROM fact_loan_monthly_snapshot WHERE reporting_month='2026-06'),
                    (SELECT ROUND(SUM(outstanding_principal), 2) FROM fact_loan_monthly_snapshot WHERE reporting_month='2026-06')
            """).fetchone()
        ),
    ))

    # 24. KPI Bounds & Vintage Sanity
    checks.append(CheckSpec(
        "KPI-24", "KPI & Vintage Bounds Check", "Financial KPI",
        "Collection efficiency, digital shares, and vintage rates are within valid financial bounds (0-115%).",
        "0 out-of-bounds KPI values",
        "KPI calculation sanity",
        None,
        lambda c: (lambda bad_ce, bad_dig, bad_vin: (bad_ce + bad_dig + bad_vin == 0, f"out_of_bounds: ce={bad_ce}, dig={bad_dig}, vintage={bad_vin}"))(
            c.execute("SELECT COUNT(*) FROM vw_portfolio_kpis_monthly WHERE collection_efficiency_pct < 0 OR collection_efficiency_pct > 115").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM vw_digital_adoption_monthly WHERE digital_value_share_pct < 0 OR digital_value_share_pct > 100").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM vw_vintage_curves WHERE vintage_repayment_rate_pct < 0 OR vintage_repayment_rate_pct > 105").fetchone()[0],
        ),
    ))

    return checks


CHECKS = _build_checks()
