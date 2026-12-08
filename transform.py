"""Transform: rebuild the DuckDB database from data/raw/ and run the tests.

Usage:
    python transform.py

Every run starts from an empty database and rebuilds every table from the
raw files, in this order:
    1. thresholds   (from config/thresholds.yml)
    2. sql/macros.sql
    3. sql/staging/*.sql   (stg_pulls first, because the others join to it)
    4. sql/mart/*.sql
    5. sql/tests/*.sql     (each returns the rows that break a rule)
Exits non-zero if any test fails, so GitHub Actions stops before alerting.
Needs no network and no credentials.
"""
import os
import sys
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "kips_bay.duckdb"   # gitignored; rebuilt every run
SQL = ROOT / "sql"


def load_thresholds(con):
    """Flatten config/thresholds.yml into a one-row table, so SQL can read
    every threshold as a column, e.g. high: extreme_ft -> high_extreme_ft."""
    config = yaml.safe_load((ROOT / "config" / "thresholds.yml").read_text())
    flat = {f"{group}_{key}": value
            for group, values in config.items() for key, value in values.items()}
    columns = ", ".join(f"? as {name}" for name in flat)
    con.execute(f"create or replace table thresholds as select {columns}", list(flat.values()))


def run_file(con, path):
    print(f"  {path.relative_to(ROOT)}")
    con.execute(path.read_text())


def run_tests(con):
    failures = 0
    for path in sorted((SQL / "tests").glob("*.sql")):
        bad_rows = con.sql(path.read_text()).fetchall()
        if bad_rows:
            failures += 1
            print(f"  FAIL {path.stem}: {len(bad_rows)} row(s), e.g. {bad_rows[:3]}")
        else:
            print(f"  pass {path.stem}")
    return failures


def main():
    os.chdir(ROOT)   # SQL reads raw files with paths relative to the repo
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))

    print("build:")
    load_thresholds(con)
    run_file(con, SQL / "macros.sql")
    staging = sorted((SQL / "staging").glob("*.sql"),
                     key=lambda p: (p.stem != "stg_pulls", p.stem))
    for path in staging:
        run_file(con, path)
    for path in sorted((SQL / "mart").glob("*.sql")):
        run_file(con, path)

    print("tests:")
    failures = run_tests(con)

    print("row counts:")
    for (table,) in con.sql("select table_name from information_schema.tables "
                            "order by table_name").fetchall():
        n = con.sql(f"select count(*) from {table}").fetchall()[0][0]
        print(f"  {table:26} {n:6,}")
    con.close()

    if failures:
        sys.exit(f"{failures} test(s) failed")
    print("all tests passed")


if __name__ == "__main__":
    main()
