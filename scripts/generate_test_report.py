"""Generate comprehensive Raw vs Curated Automated Test Report (docs/test_report.md)."""

from pathlib import Path
from tabulate import tabulate

from database.load_data import get_connection
from etl.config import DB_PATH, DOCS_DIR
from tests.checks import CHECKS


def generate_test_report(db_path: Path = DB_PATH, save_report: bool = True) -> dict:
    con = get_connection(db_path, read_only=True)
    try:
        rows = []
        raw_fail_cnt = 0
        cur_pass_cnt = 0
        cur_fail_cnt = 0

        for spec in CHECKS:
            if spec.raw_fn is not None:
                raw_ok, raw_actual = spec.raw_fn(con)
                raw_status = "PASS" if raw_ok else "FAIL"
                if not raw_ok:
                    raw_fail_cnt += 1
            else:
                raw_status = "N/A (Curated-only)"
                raw_actual = "-"

            cur_ok, cur_actual = spec.curated_fn(con)
            cur_status = "PASS" if cur_ok else "FAIL"
            if cur_ok:
                cur_pass_cnt += 1
            else:
                cur_fail_cnt += 1

            rows.append([
                spec.test_id,
                spec.test_name,
                spec.description,
                raw_status,
                raw_actual,
                cur_status,
                cur_actual,
                spec.expected_result,
                spec.associated_seeded_issue,
            ])

        table_md = tabulate(
            rows,
            headers=[
                "ID", "Test Name", "Description", "Raw Status", "Raw Actual",
                "Curated Status", "Curated Actual", "Expected Result", "Associated Seeded Issue",
            ],
            tablefmt="github",
        )

        report = "\n".join([
            "# FinSight Automated Data Quality & Reconciliation Test Report",
            "",
            f"- **Total Automated Checks**: {len(CHECKS)}",
            f"- **Raw Layer Checks Executed**: {sum(1 for c in CHECKS if c.raw_fn is not None)} (Detected {raw_fail_cnt} seeded-issue failures)",
            f"- **Curated Layer Checks Passed**: {cur_pass_cnt}/{len(CHECKS)} (`{cur_fail_cnt}` failed)",
            "",
            "## Full Test Results (Raw vs Curated)",
            "",
            table_md,
            "",
        ])

        print(report)
        if save_report:
            DOCS_DIR.mkdir(parents=True, exist_ok=True)
            (DOCS_DIR / "test_report.md").write_text(report, encoding="utf-8")

        return {
            "total_checks": len(CHECKS),
            "raw_failures_detected": raw_fail_cnt,
            "curated_passed": cur_pass_cnt,
            "curated_failed": cur_fail_cnt,
        }
    finally:
        con.close()


if __name__ == "__main__":
    generate_test_report()
