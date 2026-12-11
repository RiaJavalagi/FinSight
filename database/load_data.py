"""Load raw CSV datasets into DuckDB without silently dropping problematic records."""

from pathlib import Path
import duckdb

from etl.config import DATABASE_DIR, DB_PATH, RAW_DIR


def get_connection(db_path: Path = DB_PATH, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection."""
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path), read_only=read_only)


def load_raw_to_duckdb(db_path: Path = DB_PATH, reset: bool = True) -> dict[str, int]:
    """Initialize schema and load raw_loans.csv & raw_repayments.csv into DuckDB."""
    if reset and db_path.exists():
        db_path.unlink()

    schema_sql = (DATABASE_DIR / "schema.sql").read_text(encoding="utf-8")
    raw_loans_csv = str((RAW_DIR / "raw_loans.csv").resolve()).replace("\\", "/")
    raw_repayments_csv = str((RAW_DIR / "raw_repayments.csv").resolve()).replace("\\", "/")

    con = get_connection(db_path)
    try:
        con.execute(schema_sql)
        con.execute("DELETE FROM raw_loans;")
        con.execute("DELETE FROM raw_repayments;")

        con.execute(f"""
            INSERT INTO raw_loans
            SELECT
                loan_id,
                borrower_id,
                disbursement_date,
                branch_id,
                branch_name,
                state,
                product_name,
                product_category,
                CAST(interest_rate AS DOUBLE),
                borrower_segment,
                CAST(loan_amount AS DOUBLE),
                CAST(tenure_months AS INTEGER),
                CAST(emi_amount AS DOUBLE),
                CAST(instalments_due AS INTEGER),
                CAST(instalments_paid AS INTEGER),
                CAST(outstanding_principal AS DOUBLE),
                CAST(days_past_due AS INTEGER),
                loan_status,
                source_system,
                amount_unit
            FROM read_csv(
                '{raw_loans_csv}',
                header = true,
                all_varchar = true,
                nullstr = ''
            );
        """)

        con.execute(f"""
            INSERT INTO raw_repayments
            SELECT
                payment_id,
                loan_id,
                branch_id,
                payment_date,
                CAST(payment_amount AS DOUBLE),
                payment_channel,
                source_system,
                amount_unit
            FROM read_csv(
                '{raw_repayments_csv}',
                header = true,
                all_varchar = true,
                nullstr = ''
            );
        """)

        loans_cnt = con.execute("SELECT COUNT(*) FROM raw_loans").fetchone()[0]
        rep_cnt = con.execute("SELECT COUNT(*) FROM raw_repayments").fetchone()[0]
        return {"raw_loans_loaded": int(loans_cnt), "raw_repayments_loaded": int(rep_cnt)}
    finally:
        con.close()


if __name__ == "__main__":
    res = load_raw_to_duckdb()
    print(f"Loaded into {DB_PATH}: {res}")
