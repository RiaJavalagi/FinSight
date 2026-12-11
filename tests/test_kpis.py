"""Pytest suite for FinSight Financial KPI invariants."""

import pytest
from database.load_data import get_connection
from etl.config import DB_PATH
from tests.checks import CHECKS

KPI_CHECKS = [c for c in CHECKS if c.category == "Financial KPI"]


@pytest.fixture(scope="module")
def db_con():
    con = get_connection(DB_PATH, read_only=True)
    yield con
    con.close()


@pytest.mark.parametrize("spec", KPI_CHECKS, ids=lambda c: f"{c.test_id}_{c.test_name}")
def test_financial_kpis(db_con, spec):
    passed, actual = spec.curated_fn(db_con)
    assert passed, f"{spec.test_id} ({spec.test_name}) failed: {actual}"
