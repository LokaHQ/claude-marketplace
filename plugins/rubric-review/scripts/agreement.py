# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""How closely Claude's scores match a person's, per rubric criterion.

  uv run --script agreement.py --human human.csv --claude reviews/calibration/
  uv run --script agreement.py --human human.csv --claude claude.csv --out agreement.md

human.csv has the columns subject, rubric_id, score. score is a number, or na. --claude takes the same CSV, or a
folder holding one findings.json per subject (any depth); each file's "subject" field pairs it with the human rows.

It prints a Markdown table: for each criterion, how many subjects both scored, exact agreement, agreement within one
point, Cohen's kappa, and the average difference (Claude minus the person). Criteria to reword are marked.
Nothing leaves your computer.
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

MIN_PAIRS = 5
GOOD_EXACT = 0.7
GOOD_KAPPA = 0.4


def norm_score(value):
    if value is None:
        return "na"
    text = str(value).strip().lower()
    if text in ("", "na", "n/a", "null", "none"):
        return "na"
    try:
        num = float(text)
    except ValueError:
        raise ValueError(f'"{value}" isn\'t a score. Use a number or na.')
    return int(num) if num.is_integer() else num


def read_csv(path: Path) -> dict:
    out = {}
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = {"subject", "rubric_id", "score"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name} needs the columns subject, rubric_id and score (missing: {', '.join(sorted(missing))})")
        for row in reader:
            out[(row["subject"].strip(), row["rubric_id"].strip())] = norm_score(row["score"])
    return out


def read_findings(folder: Path) -> dict:
    out = {}
    files = sorted(p for p in folder.rglob("*") if p.is_file() and (p.name == "findings.json" or p.name.endswith(".findings.json")))
    if not files:
        raise ValueError(f"no findings.json files under {folder}")
    for p in files:
        data = json.loads(p.read_text(encoding="utf-8"))
        subject = str(data.get("subject") or p.parent.name)
        for f in data.get("findings", []):
            score = None if f.get("status") == "na" else f.get("score")
            out[(subject, str(f.get("rubric_id")))] = norm_score(score)
    return out


def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for h, c in pairs if h == c) / n
    cats = {x for pair in pairs for x in pair}
    pe = sum((sum(1 for h, _ in pairs if h == k) / n) * (sum(1 for _, c in pairs if c == k) / n) for k in cats)
    if pe == 1:
        return None  # Both raters gave every subject the same score: kappa is undefined.
    return (po - pe) / (1 - pe)


def stats(pairs):
    n = len(pairs)
    exact = sum(1 for h, c in pairs if h == c) / n if n else None
    numeric = [(h, c) for h, c in pairs if h != "na" and c != "na"]
    within = sum(1 for h, c in numeric if abs(h - c) <= 1) / len(numeric) if numeric else None
    bias = sum(c - h for h, c in numeric) / len(numeric) if numeric else None
    return {"n": n, "exact": exact, "within": within, "kappa": kappa(pairs), "bias": bias}


def verdict(s):
    if s["n"] < MIN_PAIRS:
        return f"Too few: score at least {MIN_PAIRS}"
    if (s["exact"] is not None and s["exact"] < GOOD_EXACT) or (s["kappa"] is not None and s["kappa"] < GOOD_KAPPA):
        return "Reword"
    return "OK"


def pct(x):
    return "–" if x is None else f"{x:.0%}"


def num(x, signed=False):
    return "–" if x is None else (f"{x:+.2f}" if signed else f"{x:.2f}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--human", required=True, type=Path)
    ap.add_argument("--claude", required=True, type=Path)
    ap.add_argument("--out", type=Path, help="also write the table to this Markdown file")
    a = ap.parse_args()
    try:
        human = read_csv(a.human)
        claude = read_findings(a.claude) if a.claude.is_dir() else read_csv(a.claude)
    except (OSError, ValueError) as e:
        print(f"agreement.py: {e}", file=sys.stderr)
        return 1

    by_criterion = defaultdict(list)
    for key, h in human.items():
        if key in claude:
            by_criterion[key[1]].append((h, claude[key]))
    unmatched = sorted({s for s, _ in human} - {s for s, _ in claude})
    if not by_criterion:
        print("No subject and criterion appears in both files. Check that the subject names match.", file=sys.stderr)
        return 1

    lines = [
        "| Criterion | Pairs | Exact | Within one | Kappa | Claude − person | Verdict |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for rid in sorted(by_criterion):
        s = stats(by_criterion[rid])
        lines.append(f"| {rid} | {s['n']} | {pct(s['exact'])} | {pct(s['within'])} | {num(s['kappa'])} | {num(s['bias'], True)} | {verdict(s)} |")
    s = stats([p for ps in by_criterion.values() for p in ps])
    lines.append(f"| **All** | {s['n']} | {pct(s['exact'])} | {pct(s['within'])} | {num(s['kappa'])} | {num(s['bias'], True)} | |")
    lines.append("")
    lines.append(f"Reword a criterion when exact agreement is under {GOOD_EXACT:.0%} or kappa is under {GOOD_KAPPA}. "
                 "A positive difference means Claude scores higher than the person.")
    if unmatched:
        lines.append(f"Scored by the person but not by Claude: {', '.join(unmatched)}.")
    table = "\n".join(lines)
    print(table)
    if a.out:
        a.out.write_text(table + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
