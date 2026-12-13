"""Where request time goes while the load test runs. Used by scripts/load_test.py.

Three sources, all read from the running stack:
  API        Micrometer timers, difference between the start and the end of the run
  Oracle     v$sql time per execution for the application's statements, same difference
  Sessions   v$session sampled twice a second: what active application sessions are doing
"""
import re
import subprocess
import threading
from collections import Counter

from db.common import connect, env

LINE = re.compile(r"^(\w+?)_(sum|count)(?:\{(.*)\})? (\S+)$")
LABEL = re.compile(r'(\w+)="([^"]*)"')
# metric name -> labels that tell one series from another
TIMERS = {
    "http_server_requests_seconds": ("uri",),
    "sectionpulse_ranking_db_seconds": (),
    "sectionpulse_serialize_seconds": ("uri",),
    "sectionpulse_model_call_seconds": (),
    "spring_data_repository_invocations_seconds": ("repository", "method"),
    "hikaricp_connections_acquire_seconds": (),
    "hikaricp_connections_usage_seconds": (),
}
# statement name -> text that picks out its SQL (lower case)
STATEMENTS = {
    "ranking (PL/SQL package query)": "from mv_section_month where month_start between",
    "train: train row": "from dim_train t1_0 where",
    "train: route": "from dim_train_stop ts1_0",
    "train: station names": "from dim_station s1_0",
}


def timers(text: str) -> dict:
    """{series: [total seconds, count]} from a Prometheus scrape."""
    out: dict = {}
    for line in text.splitlines():
        m = LINE.match(line)
        if not m or m[1] not in TIMERS:
            continue
        labels = dict(LABEL.findall(m[3] or ""))
        key = " ".join([m[1], *[labels.get(n, "") for n in TIMERS[m[1]]]]).strip()
        out.setdefault(key, [0.0, 0.0])[0 if m[2] == "sum" else 1] += float(m[4])
    return out


def per_call(before: dict, after: dict) -> dict:
    """{series: {"calls": n, "mean_ms": x}} for what happened between the two readings."""
    out = {}
    for key, (total, count) in sorted(after.items()):
        total0, count0 = before.get(key, (0, 0))
        if count > count0:
            out[key] = {"calls": int(count - count0), "mean_ms": round(1000 * (total - total0) / (count - count0), 2)}
    return out


def scrape() -> dict:
    return timers(subprocess.run(
        ["docker", "compose", "exec", "-T", "api", "curl", "-fsS", "http://localhost:8080/actuator/prometheus"],
        capture_output=True, text=True, check=True).stdout)


def statements(cur) -> dict:
    out = {}
    for name, needle in STATEMENTS.items():
        cur.execute("SELECT NVL(SUM(executions), 0), NVL(SUM(elapsed_time), 0), NVL(SUM(cpu_time), 0), "
                    "NVL(SUM(buffer_gets), 0) FROM v$sql WHERE parsing_schema_name = :s "
                    "AND INSTR(LOWER(sql_fulltext), :n) > 0 AND LOWER(sql_text) NOT LIKE 'explain%'",
                    s=env()["APP_USER"].upper(), n=needle)
        out[name] = [float(v) for v in cur.fetchone()]
    return out


class Profiler:
    def __init__(self):
        self.con = connect("system", env()["ORACLE_PASSWORD"])
        self.done = threading.Event()
        self.waits: Counter = Counter()
        self.samples = 0
        self.thread = threading.Thread(target=self._sample, daemon=True)

    def start(self):
        self.api = scrape()
        with self.con.cursor() as cur:
            self.sql = statements(cur)
        self.thread.start()

    def _sample(self):
        with connect("system", env()["ORACLE_PASSWORD"]) as con, con.cursor() as cur:
            while not self.done.wait(0.5):
                cur.execute("SELECT CASE state WHEN 'WAITING' THEN event ELSE 'on CPU' END FROM v$session "
                            "WHERE username = :s AND status = 'ACTIVE'", s=env()["APP_USER"].upper())
                self.waits.update(row[0] for row in cur.fetchall())
                self.samples += 1

    def stop(self) -> dict:
        self.done.set()
        self.thread.join()
        api = per_call(self.api, scrape())
        with self.con.cursor() as cur:
            after = statements(cur)
        self.con.close()
        sql = {}
        for name, (n, elapsed, cpu, gets) in after.items():
            n0, elapsed0, cpu0, gets0 = self.sql[name]
            if n > n0:  # v$sql times are in microseconds
                sql[name] = {"executions": int(n - n0), "mean_ms": round((elapsed - elapsed0) / (n - n0) / 1000, 2),
                             "mean_cpu_ms": round((cpu - cpu0) / (n - n0) / 1000, 2),
                             "buffer_gets": round((gets - gets0) / (n - n0))}
        total = sum(self.waits.values())
        return {"api_timers": api, "oracle_statements": sql,
                "active_sessions_mean": round(total / max(self.samples, 1), 2),
                "active_session_share": {k: round(v / total, 3) for k, v in self.waits.most_common(6)}}
