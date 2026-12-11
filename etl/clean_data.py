"""Staging & cleaning orchestrator for FinSight."""

from pathlib import Path
import pandas as pd

from database.load_data import get_connection
from etl.config import (
    BORROWER_SEGMENTS,
    BRANCHES,
    DB_PATH,
    LOAN_PRODUCTS,
    SQL_DIR,
    STAGING_DIR,
    STATES,
)


def _register_reference_tables(con) -> None:
    """Register canonical reference DataFrames as DuckDB tables for SQL joins/repairs."""
    states_df = pd.DataFrame([{"state_name": s["state_name"], "region": s["region"]} for s in STATES])
    branches_df = pd.DataFrame([
        {
            "branch_id": b["branch_id"],
            "branch_name": b["branch_name"],
            "state_name": b["state_name"],
            "tier": b["tier"],
        }
        for b in BRANCHES
    ])
    products_df = pd.DataFrame([
        {
            "product_name": p["product_name"],
            "interest_rate": p["interest_rate"],
            "product_category": p["product_category"],
        }
        for p in LOAN_PRODUCTS
    ])
    segments_df = pd.DataFrame([{"segment_name": s} for s in BORROWER_SEGMENTS])

    con.register("_tmp_states", states_df)
    con.register("_tmp_branches", branches_df)
    con.register("_tmp_products", products_df)
    con.register("_tmp_segments", segments_df)

    con.execute("CREATE OR REPLACE TABLE ref_states AS SELECT * FROM _tmp_states;")
    con.execute("CREATE OR REPLACE TABLE ref_branches AS SELECT * FROM _tmp_branches;")
    con.execute("CREATE OR REPLACE TABLE ref_products AS SELECT * FROM _tmp_products;")
    con.execute("CREATE OR REPLACE TABLE ref_segments AS SELECT * FROM _tmp_segments;")


def run_cleaning(db_path: Path = DB_PATH, export_staging: bool = True) -> dict:
    """Execute staging SQL scripts to clean, deduplicate, convert units, and quarantine anomalies."""
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    con = get_connection(db_path)
    try:
        _register_reference_tables(con)

        stg_loans_sql = (SQL_DIR / "staging" / "stg_loans.sql").read_text(encoding="utf-8")
        stg_rep_sql = (SQL_DIR / "staging" / "stg_repayments.sql").read_text(encoding="utf-8")

        con.execute(stg_loans_sql)
        con.execute(stg_rep_sql)

        stg_loans_cnt = con.execute("SELECT COUNT(*) FROM stg_loans").fetchone()[0]
        stg_rep_cnt = con.execute("SELECT COUNT(*) FROM stg_repayments").fetchone()[0]
        q_loans = con.execute("SELECT quarantine_reason, COUNT(*) FROM audit_quarantine_loans GROUP BY 1 ORDER BY 2 DESC").fetchall()
        q_reps = con.execute("SELECT quarantine_reason, COUNT(*) FROM audit_quarantine_repayments GROUP BY 1 ORDER BY 2 DESC").fetchall()

        if export_staging:
            con.execute(f"COPY stg_loans TO '{(STAGING_DIR / 'stg_loans.parquet').as_posix()}' (FORMAT PARQUET);")
            con.execute(f"COPY stg_repayments TO '{(STAGING_DIR / 'stg_repayments.parquet').as_posix()}' (FORMAT PARQUET);")

        return {
            "stg_loans_count": int(stg_loans_cnt),
            "stg_repayments_count": int(stg_rep_cnt),
            "quarantined_loans": {r[0]: int(r[1]) for r in q_loans},
            "quarantined_repayments": {r[0]: int(r[1]) for r in q_reps},
        }
    finally:
        con.close()


if __name__ == "__main__":
    res = run_cleaning()
    print("Cleaning & Staging completed:", res)
