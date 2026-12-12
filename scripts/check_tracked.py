"""Fail if git tracks anything that must stay local.

python3 -m scripts.check_tracked
"""
import re
import subprocess
import sys

FORBIDDEN = re.compile(r"(^|/)(data|models|target|dist|node_modules)/|(^|/)\.env(\.(?!example$)[^/]*)?$"
                       r"|\.(csv|parquet|pkl|joblib|lgb|onnx|pt|pth|model)$|^(SPEC|NOTES)\.md$")


def offenders(paths):
    return [p for p in paths if FORBIDDEN.search(p)]


def main():
    tracked = subprocess.run(["git", "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    bad = offenders(tracked)
    print("\n".join(bad) if bad else f"ok: {len(tracked)} tracked files, none forbidden")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
