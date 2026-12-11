"""One-command end-to-end FinSight pipeline runner."""

import subprocess
import sys

from database.load_data import load_raw_to_duckdb
from database.profile_data import run_profiling
from etl.clean_data import run_cleaning
from etl.generate_data import generate_synthetic_data
from etl.transform import run_transformations
from scripts.generate_test_report import generate_test_report
from scripts.independent_kpi_check import run_independent_kpi_check


def main() -> None:
    print("[1/7] Generating synthetic financial inclusion datasets...")
    gen_summary = generate_synthetic_data()
    print(f"      Generated {gen_summary['loans_injected']['total_raw_loan_rows']:,} raw loan rows & {gen_summary['repayments_injected']['total_raw_payment_rows']:,} raw repayment rows.")

    print("[2/7] Loading raw CSVs into DuckDB...")
    load_summary = load_raw_to_duckdb(reset=True)
    print(f"      Loaded: {load_summary}")

    print("[3/7] Running pre-transformation data profiling...")
    run_profiling(save_report=True)

    print("[4/7] Running staging, cleaning, deduplication, and quarantine...")
    clean_summary = run_cleaning(export_staging=True)
    print(f"      Staging counts: {clean_summary}")

    print("[5/7] Building star schema dimensions, facts, and KPI views...")
    tf_summary = run_transformations(export_processed=True)
    print(f"      Star schema counts: {tf_summary}")

    print("[6/7] Executing automated pytest suite & generating test report...")
    subprocess.run([sys.executable, "-m", "pytest", "-v"], check=True)
    generate_test_report(save_report=True)

    print("[7/7] Running independent raw-CSV KPI hand check (PAR30)...")
    run_independent_kpi_check(save_report=True)

    print("\nFinSight pipeline completed successfully! Launch dashboard with:")
    print("  streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
