"""Dimensional modelling and analytical mart transformation orchestrator."""

from pathlib import Path

from database.load_data import get_connection
from etl.config import DATABASE_DIR, DB_PATH, PROCESSED_DIR, SQL_DIR


def run_transformations(db_path: Path = DB_PATH, export_processed: bool = True) -> dict:
    """Build star schema dimensions, fact tables, audit logs, and KPI views."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = get_connection(db_path)
    try:
        # Drop and recreate star schema tables via schema.sql (avoids slow ART index row-by-row DELETE)
        for view_name in [
            "vw_portfolio_kpis_monthly",
            "vw_digital_adoption_monthly",
            "vw_vintage_curves",
        ]:
            con.execute(f"DROP VIEW IF EXISTS {view_name};")

        for tbl_name in [
            "fact_loan_monthly_snapshot",
            "fact_repayment",
            "fact_loan",
            "dim_branch",
            "dim_state",
            "dim_loan_product",
            "dim_borrower_segment",
            "dim_date",
        ]:
            con.execute(f"DROP TABLE IF EXISTS {tbl_name};")

        con.execute((DATABASE_DIR / "schema.sql").read_text(encoding="utf-8"))

        sql_files = [
            SQL_DIR / "dimensions" / "build_dimensions.sql",
            SQL_DIR / "facts" / "build_fact_loan.sql",
            SQL_DIR / "facts" / "build_fact_repayment.sql",
            SQL_DIR / "facts" / "build_fact_loan_monthly_snapshot.sql",
            SQL_DIR / "analytics" / "kpi_views.sql",
        ]
        for sql_file in sql_files:
            con.execute(sql_file.read_text(encoding="utf-8"))

        # Audit missing branch-month combinations in fact_repayment (explicitly documented, never fabricated)
        con.execute("DELETE FROM audit_missing_branch_months;")
        con.execute("""
            INSERT INTO audit_missing_branch_months (
                branch_id, branch_name, state_name, reporting_month, table_name,
                expected_records_flag, actual_records, explanation
            )
            WITH active_months AS (
                SELECT DISTINCT d.year_month AS reporting_month
                FROM fact_repayment fr
                INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
            ),
            expected AS (
                SELECT b.branch_key, b.branch_id, b.branch_name, s.state_name, m.reporting_month
                FROM dim_branch b
                INNER JOIN dim_state s ON b.state_key = s.state_key
                CROSS JOIN active_months m
            ),
            observed AS (
                SELECT fr.branch_key, d.year_month AS reporting_month, COUNT(*) AS cnt
                FROM fact_repayment fr
                INNER JOIN dim_date d ON fr.payment_date_key = d.date_key
                GROUP BY 1, 2
            )
            SELECT
                e.branch_id,
                e.branch_name,
                e.state_name,
                e.reporting_month,
                'fact_repayment' AS table_name,
                TRUE AS expected_records_flag,
                COALESCE(o.cnt, 0) AS actual_records,
                CASE
                    WHEN e.branch_id = 'BR-MP-03' AND e.reporting_month = '2025-08'
                        THEN 'Known CBS batch outage for BR-MP-03 in 2025-08; zero repayments posted in source extract. Portfolio snapshot retained.'
                    ELSE 'Unexplained missing branch-month'
                END AS explanation
            FROM expected e
            LEFT JOIN observed o
                ON e.branch_key = o.branch_key AND e.reporting_month = o.reporting_month
            WHERE COALESCE(o.cnt, 0) = 0;
        """)

        counts = {
            "dim_date": con.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0],
            "dim_state": con.execute("SELECT COUNT(*) FROM dim_state").fetchone()[0],
            "dim_branch": con.execute("SELECT COUNT(*) FROM dim_branch").fetchone()[0],
            "dim_loan_product": con.execute("SELECT COUNT(*) FROM dim_loan_product").fetchone()[0],
            "dim_borrower_segment": con.execute("SELECT COUNT(*) FROM dim_borrower_segment").fetchone()[0],
            "fact_loan": con.execute("SELECT COUNT(*) FROM fact_loan").fetchone()[0],
            "fact_repayment": con.execute("SELECT COUNT(*) FROM fact_repayment").fetchone()[0],
            "fact_loan_monthly_snapshot": con.execute("SELECT COUNT(*) FROM fact_loan_monthly_snapshot").fetchone()[0],
            "audit_missing_branch_months": con.execute("SELECT COUNT(*) FROM audit_missing_branch_months").fetchone()[0],
        }

        if export_processed:
            for tbl in [
                "dim_date", "dim_state", "dim_branch", "dim_loan_product", "dim_borrower_segment",
                "fact_loan", "fact_repayment", "fact_loan_monthly_snapshot",
            ]:
                out_path = (PROCESSED_DIR / f"{tbl}.parquet").as_posix()
                con.execute(f"COPY {tbl} TO '{out_path}' (FORMAT PARQUET);")

        return {k: int(v) for k, v in counts.items()}
    finally:
        con.close()


if __name__ == "__main__":
    res = run_transformations()
    print("Star schema transformation completed:", res)
