"""Load Oracle only if it is not loaded yet (used by docker compose).

python -m db.ensure_loaded        set FORCE_RELOAD=1 to load again after rebuilding the data
"""
import os
import sys

import oracledb

from db import setup
from db.common import ROOT, connect


def loaded() -> bool:
    try:
        with connect() as con, con.cursor() as cur:
            cur.execute("SELECT (SELECT COUNT(artefact) FROM dim_section), (SELECT COUNT(*) FROM mv_section_month) "
                        "FROM dual")
            flagged, rolled_up = cur.fetchone()
            return flagged > 0 and rolled_up > 0
    except oracledb.DatabaseError as e:
        if e.args[0].code not in (942, 904):  # no table, or a schema from before the artefact column
            raise
        return False


def main():
    if os.environ.get("FORCE_RELOAD") != "1" and loaded():
        print("Oracle is already loaded")
        return
    needed = ["data/processed/section_day", "data/processed/ml/sections.parquet", "data/raw/train_details.csv",
              "models/history.parquet"]
    missing = [p for p in needed if not (ROOT / p).exists()]
    if missing:
        sys.exit(f"cannot load Oracle, build these first (see README): {', '.join(missing)}")
    setup.main()


if __name__ == "__main__":
    main()
