from pathlib import Path
import json, re, sys

ROOT = Path(__file__).resolve().parents[1]
TRACES_DIR = ROOT / "data" / "traces"

# Only pick files that look like daily traces: YYYY-MM-DD.jsonl (exclude metrics.jsonl)
daily = [p for p in TRACES_DIR.glob("*.jsonl") if re.match(r"\d{4}-\d{2}-\d{2}\.jsonl$", p.name)]
daily = sorted(daily, key=lambda p: p.stat().st_mtime, reverse=True)
if not daily:
    sys.exit(f"No daily trace files found under {TRACES_DIR}")

latest = daily[0]

def last_valid_with_runs(path: Path):
    for ln in reversed(path.read_text(encoding="utf-8").splitlines()):
        ln = ln.strip()
        if not ln:
            continue
        try:
            rec = json.loads(ln)
        except Exception:
            continue
        if (rec.get("runs") or []):
            return rec
    return None

rec = last_valid_with_runs(latest)
if rec is None:
    sys.exit(f"{latest} has no valid lines with runs; create a new trace and retry.")

run0 = rec["runs"][0]
obs  = run0["obs"]
plan = run0["plan"]["plan"]

print("file:", latest)
print("instruction:", rec.get("instruction",""))
print("#nodes:", len(obs.get("nodes", [])))
print("#actions:", len(plan))
