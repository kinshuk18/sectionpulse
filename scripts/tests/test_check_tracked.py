import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.check_tracked import offenders  # noqa: E402


def test_forbidden_paths_are_caught():
    bad = [".env", "api/.env.local", "data/raw/a.csv", "models/p50.txt", "api/target/x.jar",
           "web/dist/index.html", "web/node_modules/a/b.js", "x.parquet", "SPEC.md"]
    assert offenders(bad) == bad


def test_normal_paths_pass():
    assert offenders([".env.example", "docs/DATA.md", "web/src/app/app.spec.ts", "db/common.py"]) == []
