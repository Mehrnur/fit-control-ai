import os
from pathlib import Path

import psycopg
import pytest

ADMIN_URL = os.getenv("TEST_ADMIN_DATABASE_URL", "postgresql://fit:fit@localhost:5432/postgres")
TEST_DB = "fitfood_test"
TEST_URL = os.getenv("TEST_DATABASE_URL", f"postgresql://fit:fit@localhost:5432/{TEST_DB}")
os.environ["DATABASE_URL"] = TEST_URL
os.environ["AUTH_DEV_HEADER"] = "true"
os.environ.pop("OPENAI_API_KEY", None)
FIXTURE = Path(__file__).parent / "fixtures" / "usda_csv"


@pytest.fixture(scope="session")
def db_url():
    with psycopg.connect(ADMIN_URL, autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {TEST_DB}")
    from fitfood import seed
    from fitfood.db import connect, migrate
    conn = connect(TEST_URL)
    migrate(conn)
    with conn.transaction():
        seed.seed_reference(conn)
    conn.close()
    return TEST_URL


@pytest.fixture(scope="session")
def imported(db_url):
    """SR Legacy + Foundation fixture imported once."""
    from fitfood.importers.usda_importer import iter_csv_records, run_import
    r1 = run_import(iter_csv_records(FIXTURE, "sr_legacy"), "USDA_SR_LEGACY", "fixture", "x")
    r2 = run_import(iter_csv_records(FIXTURE, "foundation"), "USDA_FOUNDATION", "fixture", "y")
    return {"sr": r1, "foundation": r2}


@pytest.fixture
def conn(db_url):
    from fitfood.db import connect
    c = connect(db_url)
    yield c
    c.rollback()
    c.close()
