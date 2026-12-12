"""Run db/tests/test_plsql.sql and print DBMS_OUTPUT. Exits non-zero on the first failure.

.venv/bin/python -m db.run_tests
"""
from db.common import ROOT, connect, statements


def main():
    with connect() as con, con.cursor() as cur:
        cur.callproc("dbms_output.enable", [None])
        n = 0
        for sql in statements(ROOT / "db" / "tests" / "test_plsql.sql"):
            cur.execute(sql)
            line, status = cur.var(str), cur.var(int)
            while True:
                cur.callproc("dbms_output.get_line", [line, status])
                if status.getvalue() != 0:
                    break
                print(line.getvalue())
            n += 1
    print(f"{n} PL/SQL test blocks passed")


if __name__ == "__main__":
    main()
