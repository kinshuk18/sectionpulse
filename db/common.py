"""Connection settings from .env and a small runner for SQL files split on "/" lines."""
import os
from pathlib import Path

import oracledb

ROOT = Path(__file__).resolve().parents[1]


def env() -> dict:
    values = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    return values | {k: v for k, v in os.environ.items() if k in values or k.startswith(("ORACLE_", "APP_"))}


def dsn(cfg: dict) -> str:
    return f"{cfg.get('ORACLE_HOST', 'localhost')}:{cfg.get('ORACLE_PORT', '1521')}/FREEPDB1"


def connect(user: str | None = None, password: str | None = None) -> oracledb.Connection:
    cfg = env()
    return oracledb.connect(user=user or cfg["APP_USER"], password=password or cfg["APP_USER_PASSWORD"],
                            dsn=dsn(cfg))


def statements(path: Path):
    block = []
    for line in path.read_text().splitlines():
        if line.strip() == "/":
            sql = "\n".join(block).strip()
            block = []
            if sql:
                yield sql
        else:
            block.append(line)
    rest = [ln for ln in block if ln.strip() and not ln.lstrip().startswith("--")]
    if rest:
        raise ValueError(f"{path}: statement without a closing '/'")


def run_file(cur: oracledb.Cursor, path: Path) -> None:
    for sql in statements(path):
        cur.execute(sql)
        if cur.warning:  # PL/SQL objects created with compilation errors only warn
            raise RuntimeError(f"{path.name}: {cur.warning.message}")
