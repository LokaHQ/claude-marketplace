# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Checks a findings.json against its rubric and the text that was reviewed.

It fails the file when a finding cites a rubric ID that isn't in the rubric, when a quote isn't in source.txt, when a
score is outside the rubric's scale, or when a criterion has no finding. Claude then fixes the findings before
anyone sees the report.

  uv run --script check_findings.py reviews/offer-email/findings.json    check one file and print its summary

As a hook it reads the PostToolUse event on stdin. It starts with the standard library only, and stops at once unless
the written file is a rubric-review findings file: named findings.json and holding a rubric and findings. Only then
does it need PyYAML, pinned above; if it's missing, the script runs itself again with `uv run --script`.

It reads only the findings file, the rubric and source.txt, and only inside the project (or, run by hand, the findings file's folder)
or the plugin's own rubrics. It writes nothing, runs nothing else and uses no network.

Exit 0 when the file passes or isn't a findings file, 2 when it fails, with the reasons on stderr.
"""

import json
import os
import re
import sys
import unicodedata
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
RUBRICS = PLUGIN_ROOT / "references" / "rubrics"
REEXEC = "RUBRIC_REVIEW_CHECK_REEXEC"
STATUSES = {"met", "partly_met", "not_met", "na"}
SEVERITIES = {"critical", "major", "minor"}

# Typographic characters people and PDFs swap freely. Quotes are compared after mapping them to plain ones.
SWAPS = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
    "–": "-", "—": "-", "‒": "-", "−": "-",
    " ": " ", " ": " ", " ": " ", "…": "...",
})


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(SWAPS)
    return re.sub(r"\s+", " ", text).strip()


def is_findings_file(path: Path) -> bool:
    return path.name == "findings.json" or path.name.endswith(".findings.json")


def inside(path: Path, roots: list) -> bool:
    """True when the path, with links and .. resolved, is under one of the roots."""
    real = path.resolve()
    return any(real == r or r in real.parents for r in roots)


def resolve_rubric(ref: str, base: Path, roots: list) -> Path:
    """A path relative to the findings file or the project, or the name of a rubric shipped with the plugin."""
    candidates = [Path(ref)] if Path(ref).is_absolute() else [base / ref, Path.cwd() / ref]
    if "/" not in ref and "\\" not in ref:
        candidates.append(RUBRICS / (ref if ref.endswith((".yaml", ".yml")) else f"{ref}.yaml"))
    for c in candidates:
        if c.is_file() and inside(c, roots + [RUBRICS.resolve()]):
            return c
    raise FileNotFoundError(f'the rubric "{ref}" wasn\'t found in this project or among the plugin\'s rubrics')


def criteria_of(rubric: dict) -> dict:
    out = {}
    for section in rubric.get("sections") or []:
        if not isinstance(section, dict):
            continue
        for c in section.get("criteria") or []:
            if isinstance(c, dict) and "id" in c:
                out[str(c["id"])] = c
    return out


def summarise(findings: list, criteria: dict, hi) -> dict:
    """The weighted score (0 to 1, leaving out na) and the critical criteria that weren't fully met."""
    earned = possible = 0.0
    critical = []
    for f in findings:
        crit = criteria[str(f["rubric_id"])]
        if f.get("status") == "na":
            continue
        weight = float(crit.get("weight", 1))
        earned += weight * float(f["score"]) / float(hi)
        possible += weight
        if crit.get("severity", "major") == "critical" and f.get("status") in ("not_met", "partly_met"):
            critical.append(str(f["rubric_id"]))
    return {"weighted_score": round(earned / possible, 3) if possible else None, "critical_misses": critical}


def check(path: Path, roots: list, summary: dict = None) -> list:
    """Returns a list of problems; empty when the file passes. Fills `summary` when it passes."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"{path.name} isn't readable JSON: {e}"]
    problems = []
    for key in ("rubric", "rubric_version", "source", "subject", "findings"):
        if key not in data:
            problems.append(f'it has no "{key}" field')
    if not problems and not isinstance(data["findings"], list):
        problems.append('"findings" must be a list')
    if problems:
        return problems

    import yaml  # main() made sure it's there.

    base = path.parent
    try:
        rubric_path = resolve_rubric(str(data["rubric"]), base, roots)
        rubric = yaml.safe_load(rubric_path.read_text(encoding="utf-8"))
    except (OSError, FileNotFoundError) as e:
        return [f"can't read the rubric: {e}"]
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        return [f"the rubric {rubric_path.name} isn't valid YAML" + (f" (line {mark.line + 1})" if mark else "")]
    if not isinstance(rubric, dict):
        return [f"the rubric {rubric_path.name} isn't a rubric: see references/rubric-schema.md"]
    criteria = criteria_of(rubric)
    if not criteria:
        return [f"the rubric {rubric_path.name} has no criteria"]
    if str(rubric.get("version")) != str(data["rubric_version"]):
        problems.append(f'rubric_version is "{data["rubric_version"]}" but the rubric file is version "{rubric.get("version")}"')

    source_path = Path(data["source"]) if Path(data["source"]).is_absolute() else base / data["source"]
    if not inside(source_path, roots):
        return problems + [f'source "{data["source"]}" is outside this project. Save source.txt next to findings.json.']
    try:
        source = normalise(source_path.read_text(encoding="utf-8"))
    except OSError:
        return problems + [f"source.txt wasn't found at {source_path}. Save the exact text you reviewed there."]

    scale = rubric.get("scale") or {}
    lo, hi = scale.get("min", 0), scale.get("max", 2)
    seen = {}
    for i, f in enumerate(data["findings"]):
        rid = str(f.get("rubric_id", ""))
        where = f"finding {i + 1} ({rid or 'no rubric_id'})"
        if rid not in criteria:
            problems.append(f"{where}: {rid or 'the empty ID'} isn't a criterion in {rubric_path.name}")
            continue
        seen[rid] = seen.get(rid, 0) + 1
        crit = criteria[rid]
        status = f.get("status")
        if status not in STATUSES:
            problems.append(f"{where}: status must be one of {', '.join(sorted(STATUSES))}")
        if not str(f.get("rationale", "")).strip():
            problems.append(f"{where}: it has no rationale")
        if f.get("severity") is not None and f["severity"] not in SEVERITIES:
            problems.append(f"{where}: severity must be critical, major or minor")
        score = f.get("score")
        if status == "na":
            if score is not None:
                problems.append(f"{where}: a criterion marked na takes score null")
        elif not isinstance(score, (int, float)) or isinstance(score, bool) or not lo <= score <= hi:
            problems.append(f"{where}: score {score!r} is outside the rubric's scale, {lo} to {hi}")

        quotes = f.get("quote")
        quotes = [quotes] if isinstance(quotes, str) else (quotes or [])
        quotes = [q for q in quotes if isinstance(q, str) and q.strip()]
        absence_ok = crit.get("evidence") == "absence" and status in ("not_met", "partly_met")
        if not quotes and status != "na" and not absence_ok:
            problems.append(f"{where}: it has no quote. Quote the passage the score rests on.")
        for q in quotes:
            if normalise(q) not in source:
                short = q if len(q) <= 80 else q[:77] + "..."
                problems.append(f'{where}: the quote "{short}" isn\'t in source.txt. Quote the source word for word.')

    for rid in criteria:
        if rid not in seen:
            problems.append(f"{rid} has no finding. Every criterion needs one, marked na if it doesn't apply.")
        elif seen[rid] > 1:
            problems.append(f"{rid} has {seen[rid]} findings. Merge them into one, with a list of quotes.")
    if not problems and summary is not None:
        summary.update(summarise(data["findings"], criteria, hi))
    return problems


def ours(path: Path) -> bool:
    """Other tools write files called findings.json too. Ours hold a rubric, a source and a list of findings."""
    if not is_findings_file(path):
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and all(k in data for k in ("rubric", "source", "findings"))


def main() -> int:
    args = sys.argv[1:]
    hook = "--hook" in args
    roots = [Path(a[len("--root="):]) for a in args if a.startswith("--root=")]
    paths = [Path(a) for a in args if not a.startswith("--")]
    if not paths and not hook:
        # Hook mode: the PostToolUse event arrives on stdin.
        hook = True
        try:
            event = json.load(sys.stdin)
        except ValueError:
            return 0
        file_path = (event.get("tool_input") or {}).get("file_path")
        if not file_path or not ours(Path(file_path)):
            return 0
        paths = [Path(file_path)]
        roots += [Path(d) for d in (event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")) if d]

    try:
        import yaml  # noqa: F401
    except ImportError:
        if os.environ.get(REEXEC):
            print("check_findings.py needs PyYAML. Run it with: uv run --script check_findings.py <findings.json>", file=sys.stderr)
            return 1
        os.environ[REEXEC] = "1"
        argv = ["uv", "run", "--quiet", "--script", __file__] + (["--hook"] if hook else [])
        argv += [f"--root={r}" for r in roots] + [str(p) for p in paths]
        try:
            os.execvp("uv", argv)
        except OSError:
            print("The rubric-review evidence check needs uv. Install it from the uv docs, then write the file again.", file=sys.stderr)
            return 1

    roots = [r.resolve() for r in roots + [Path.cwd()]]
    failed = False
    for p in paths:
        summary = {}
        # A person running it by hand may check a file anywhere; the hook trusts only the project.
        problems = check(p, roots if hook else roots + [p.parent.resolve()], summary)
        if problems:
            failed = True
            print(f"{p} failed the evidence check:", file=sys.stderr)
            for msg in problems:
                print(f"  - {msg}", file=sys.stderr)
        else:
            print(f"{p}: every finding cites a rubric ID and quotes the source.")
            if not hook:
                print(json.dumps({"summary": summary}))
    if failed:
        print("Fix these findings and write the file again. Don't drop a criterion to make the check pass.", file=sys.stderr)
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
