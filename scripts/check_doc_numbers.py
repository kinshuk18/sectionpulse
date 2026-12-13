"""Check that every number in a Markdown file appears in reports/*.json.

python3 -m scripts.check_doc_numbers                 README.md (fails on any unmatched number)
python3 -m scripts.check_doc_numbers docs/ML.md ...  other files
python3 -m scripts.check_doc_numbers --all           README, docs/*.md, the web app's page text and
                                                     web/public/headline.json

What counts as a number: any figure in prose or tables, such as 15.90, 86.2%, 2,821 or 2026.
Skipped: fenced code blocks (commands and the diagram), inline code, link targets, and figures
glued to letters, so P50/P90, k6 and file names are not numbers.

A number matches if some value in reports/*.json, or some figure inside a string there (such
as the dates in "2026-01-01..2026-02-07"), rounds to it at the precision shown. A percentage
also matches a fraction (0.897 -> 89.7%).

Limit: this proves the figure exists in a report, not that it sits next to the right label.
scripts/tests/test_docs_numbers.py pairs the headline figures with their keys.
"""
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = re.compile(r"(?<![\w.\-/])(?<!\d,)(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)(%?)(?![\w/]|\.\d)")


def report_values(folder: Path = ROOT / "reports") -> list:
    values = []

    def walk(v):
        if isinstance(v, bool):
            return
        if isinstance(v, (int, float)):
            values.append(float(v))
        elif isinstance(v, str):
            values.extend(float(x) for x in re.findall(r"\d+(?:\.\d+)?", v))
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(k)
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    for path in sorted(folder.glob("*.json")):
        # one row for each of thousands of sections: almost any number would "match" it
        if path.name == "section_cards.json":
            continue
        walk(json.loads(path.read_text()))
    return values


def prose(markdown: str) -> str:
    text = re.sub(r"```.*?```", " ", markdown, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    return re.sub(r"<!--.*?-->", " ", text, flags=re.S)


def numbers(markdown: str) -> list:
    return [(m.group(1), m.group(2) == "%") for m in NUMBER.finditer(prose(markdown))]


def matches(token: str, percent: bool, values: list) -> bool:
    shown = abs(Decimal(token.replace(",", "")))
    places = len(token.split(".")[1]) if "." in token else 0
    step = Decimal(1).scaleb(-places)
    for v in values:
        for candidate in ((v, v * 100) if percent else (v,)):
            # either half up on the stored text (by hand) or Python's own formatting (f-strings)
            if (abs(Decimal(repr(candidate))).quantize(step, ROUND_HALF_UP) == shown
                    or abs(Decimal(f"{candidate:.{places}f}")) == shown):
                return True
    return False


def unmatched(markdown: str, values: list) -> list:
    return [t + ("%" if p else "") for t, p in numbers(markdown) if not matches(t, p, values)]


# Settings, not measurements: the card rule (90 days, 100 train runs), the colour bands, the
# 90% target, the 500-row ceiling and the top-10/20 labels. Each is named where it is set.
WEB_SETTINGS = {"8", "12", "20", "90", "90%", "100", "500", "10", "1", "2", "3"}


def web_text() -> str:
    """The words of every page template, without Angular expressions, tags or attributes."""
    out = []
    for path in sorted((ROOT / "web" / "src" / "app").glob("*.ts")):
        if path.name.endswith(".spec.ts"):
            continue
        for template in re.findall(r"template: `(.*?)`,", path.read_text(), flags=re.S):
            text = re.sub(r"\{\{.*?\}\}", " ", template, flags=re.S)
            text = re.sub(r"<[^>]*>", " ", text, flags=re.S)
            out.append(text)
    return "\n".join(out)


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if "--all" in args:
        from scripts.export_headline import OUT, headline
        failed = main(["README.md"] + [str(p.relative_to(ROOT)) for p in sorted((ROOT / "docs").glob("*.md"))
                                        if p.name not in ("LOAD.md", "API.md", "REVIEW.md")])
        bad = [t for t in unmatched(web_text(), report_values()) if t not in WEB_SETTINGS]
        print(f"web page text: {'all numbers found' if not bad else 'not in reports: ' + ', '.join(sorted(set(bad)))}")
        stale = json.loads(OUT.read_text()) != headline()
        print("web/public/headline.json: " + ("OUT OF DATE" if stale else "matches reports"))
        return 1 if failed or bad or stale else 0
    files = args or ["README.md"]
    values = report_values()
    failed = False
    for name in files:
        bad = unmatched((ROOT / name).read_text(), values)
        total = len(numbers((ROOT / name).read_text()))
        if bad:
            failed = True
            print(f"{name}: {len(bad)} of {total} numbers not in reports/*.json: {', '.join(sorted(set(bad)))}")
        else:
            print(f"{name}: all {total} numbers found in reports/*.json")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
