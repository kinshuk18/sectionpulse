"""(Re)create the schema the API integration tests use: <APP_USER>_test with tiny hand-made rows.

.venv/bin/python -m db.test_schema

Same SQL files as the real schema, so the tests exercise the real PL/SQL. Nothing here is a result.
"""
import oracledb

from db.common import ROOT, connect, env, run_file


def main():
    cfg = env()
    user, password = f"{cfg['APP_USER']}_test", cfg["APP_USER_PASSWORD"]
    with connect("system", cfg["ORACLE_PASSWORD"]) as admin, admin.cursor() as cur:
        try:
            cur.execute(f"DROP USER {user} CASCADE")
        except oracledb.DatabaseError as e:
            if e.args[0].code != 1918:  # user does not exist
                raise
        cur.execute(f'CREATE USER {user} IDENTIFIED BY "{password}" DEFAULT TABLESPACE users '
                    "QUOTA UNLIMITED ON users")
        cur.execute(f"GRANT CONNECT, RESOURCE, CREATE MATERIALIZED VIEW TO {user}")
    with connect(user, password) as con, con.cursor() as cur:
        for name in ("sql/01_schema.sql", "sql/02_tuning.sql", "sql/03_package.sql", "tests/api_fixture.sql"):
            run_file(cur, ROOT / "db" / name)
        cur.callproc("pkg_bottleneck.refresh_all")
        con.commit()
    print(f"test schema {user} ready")


if __name__ == "__main__":
    main()
