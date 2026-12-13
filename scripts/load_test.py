"""Run infra/k6/load.js against the running compose stack and write reports/load_metrics.json.

.venv/bin/python -m scripts.load_test after      (USERS=50 HOLD=2m by default; "before" or "after")

While k6 runs, scripts/profile_api.py records where the server spent the time.

The load generator runs on the same machine as the whole stack, so this is a laptop figure.
"""
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date
from pathlib import Path

from db.common import ROOT, env
from scripts.profile_api import Profiler

K6_IMAGE = "grafana/k6:2.4.0"


def trend(metrics, name):
    v = metrics[name]["values"]
    return {k: round(v[k], 1) for k in ("med", "p(90)", "p(95)", "p(99)", "max")}


def container_cpu() -> dict:
    """One `docker stats` sample: percent of one CPU thread, per compose container."""
    out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}}"],
                         capture_output=True, text=True, check=True).stdout
    return {name.removeprefix("sectionpulse-").removesuffix("-1"): float(cpu.rstrip("%"))
            for name, cpu in (line.split() for line in out.splitlines()) if name.startswith("sectionpulse-")}


def report(summary: dict, users: int, hold: str) -> dict:
    m = summary["metrics"]
    return {
        "date": str(date.today()), "tool": K6_IMAGE, "virtual_users": users, "hold_at_peak": hold,
        "think_time_seconds": 1,
        "requests": int(m["http_reqs"]["values"]["count"]),
        "requests_per_second": round(m["http_reqs"]["values"]["rate"], 1),
        "failed_share": round(m["http_req_failed"]["values"]["rate"], 5),
        "forecast_fallbacks": int(m.get("forecast_fallbacks", {}).get("values", {}).get("count", 0)),
        "latency_ms": trend(m, "http_req_duration"),
        "latency_ms_by_endpoint": {
            e: trend(m, f"http_req_duration{{endpoint:{e}}}") for e in ("ranking", "series", "train", "forecast")},
    }


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else ""
    if label not in ("before", "after"):
        raise SystemExit("say which run this is: before or after")
    users, hold = int(os.environ.get("USERS", "50")), os.environ.get("HOLD", "2m")
    with tempfile.TemporaryDirectory() as out:
        os.chmod(out, 0o777)  # k6 runs as its own user inside the container
        cpu: dict = {}
        sampler = threading.Thread(target=lambda: (time.sleep(80), cpu.update(container_cpu())), daemon=True)
        sampler.start()  # 80 s in: past the 20 s ramp, inside the default 2 min hold
        profiler = Profiler()
        profiler.start()
        done = subprocess.run(
            ["docker", "run", "--rm", "--network", "sectionpulse_default",
             "-v", f"{ROOT / 'infra' / 'k6'}:/scripts:ro", "-v", f"{out}:/out",
             "-e", "VIEWER_PASSWORD", "-e", f"USERS={users}", "-e", f"HOLD={hold}",
             K6_IMAGE, "run", "/scripts/load.js"],
            env=os.environ | {"VIEWER_PASSWORD": env()["VIEWER_PASSWORD"]})
        profile = profiler.stop()
        summary = Path(out) / "summary.json"
        if not summary.exists():
            raise SystemExit(f"k6 produced no summary (exit {done.returncode})")
        result = report(json.loads(summary.read_text()), users, hold)
    memory = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                  if line.startswith("MemTotal"))
    result["machine"] = {"cpu_threads": os.cpu_count(), "memory_gib": round(memory / 1048576, 1),
                         "system": platform.system(), "note": "load generator and stack on one machine"}
    result["cpu_percent_one_sample_at_80s"] = cpu
    result["thresholds_passed"] = done.returncode == 0
    result["profile"] = profile
    path = ROOT / "reports" / "load_metrics.json"
    runs = json.loads(path.read_text())
    runs = runs if "before" in runs or "after" in runs else {"earlier_run": runs}
    path.write_text(json.dumps(runs | {label: result}, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
