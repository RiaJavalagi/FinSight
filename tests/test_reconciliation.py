"""Pytest suite for FinSight Reconciliation checks."""

import pytest
from database.load_data import get_connection
from etl.config import DB_PATH
from tests.checks import CHECKS

REC_CHECKS = [c for c in CHECKS if c.category == "Reconciliation"]


@pytest.fixture(scope="module")
def db_con():
    con = get_connection(DB_PATH, read_only=True)
    yield con
    con.close()


@pytest.mark.parametrize("spec", REC_CHECKS, ids=lambda c: f"{c.test_id}_{c.test_name}")
def test_curated_reconciliation(db_con, spec):
    passed, actual = spec.curated_fn(db_con)
    assert passed, f"{spec.test_id} ({spec.test_name}) failed: {actual}"
