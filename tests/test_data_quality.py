"""Pytest suite for FinSight Data Quality checks (Raw failures & Curated passes)."""

import pytest
from database.load_data import get_connection
from etl.config import DB_PATH
from tests.checks import CHECKS

DQ_CHECKS = [c for c in CHECKS if c.category in ("Data Quality", "Referential Integrity", "Business Rule", "Completeness", "Domain Integrity", "Unit Standardization", "Dimensional Model")]
RAW_FAIL_EXPECTED = [c for c in DQ_CHECKS if c.raw_fn is not None and c.test_id != "DQ-09"]


@pytest.fixture(scope="module")
def db_con():
    con = get_connection(DB_PATH, read_only=True)
    yield con
    con.close()


@pytest.mark.parametrize("spec", DQ_CHECKS, ids=lambda c: f"{c.test_id}_{c.test_name}")
def test_curated_data_quality(db_con, spec):
    passed, actual = spec.curated_fn(db_con)
    assert passed, f"{spec.test_id} ({spec.test_name}) failed on curated layer: {actual}"


@pytest.mark.parametrize("spec", RAW_FAIL_EXPECTED, ids=lambda c: f"RAW_{c.test_id}")
def test_raw_layer_detects_seeded_issues(db_con, spec):
    passed, actual = spec.raw_fn(db_con)
    assert not passed, f"Expected {spec.test_id} to FAIL on uncleaned raw layer, but it passed: {actual}"
