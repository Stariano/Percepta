import json, random, re
from typing import List, Tuple
from pathlib import Path
from torch.utils.data import Dataset

def _norm(p: str) -> Path:
    return Path(p).expanduser().resolve()

def _is_daily_jsonl(p: Path) -> bool:
    # keep YYYY-MM-DD.jsonl, drop metrics.jsonl and anything else
    return (p.suffix == ".jsonl") and bool(re.match(r"\d{4}-\d{2}-\d{2}\.jsonl$", p.name))

class UIPlanningDataset(Dataset):
    def __init__(self, roots: List[str], max_samples=None, max_resamples=20):
        self.paths: List[Tuple[Path,str]] = []  # (path, kind) kind in {"json","jsonl"}
        for root in roots:
            rp = _norm(root)
            if rp.is_dir():
                for p in rp.glob("*.json"):    # allow converted JSONs
                    self.paths.append((p, "json"))
                for p in rp.glob("*.jsonl"):   # only keep daily trace jsonl
                    if _is_daily_jsonl(p):
                        self.paths.append((p, "jsonl"))
            else:
                if rp.suffix == ".jsonl" and not _is_daily_jsonl(rp):
                    # ignore non-daily jsonl (e.g., metrics.jsonl)
                    continue
                self.paths.append((rp, "jsonl" if rp.suffix==".jsonl" else "json"))
        if not self.paths:
            raise RuntimeError("No valid dataset files found (daily traces or converted JSONs).")
        self.paths.sort()
        if max_samples:
            self.paths = self.paths[:max_samples]
        self.max_resamples = max_resamples

    def __len__(self):
        return max(1, len(self.paths))

    def _read_json(self, p: Path):
        return json.loads(p.read_text(encoding="utf-8"))

    def _read_jsonl_random(self, p: Path):
        lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if not lines:
            return {}
        return json.loads(random.choice(lines))

    def _read_jsonl_last_valid(self, p: Path):
        for ln in p.read_text(encoding="utf-8").splitlines()[::-1]:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = json.loads(ln)
            except Exception:
                continue
            if (rec.get("runs") or []):
                return rec
        return {}

    def _normalize_item(self, rec):
        runs = rec.get("runs") or []
        run  = runs[0] if runs else {}
        obs  = run.get("obs") or {"nodes": [], "url": ""}
        plan = (run.get("plan") or {}).get("plan") or []
        return {
            "instruction": rec.get("instruction",""),
            "url": obs.get("url",""),
            "nodes": obs.get("nodes", []),
            "actions": plan
        }

    def __getitem__(self, idx):
        # try multiple times to avoid empty-run lines
        for _ in range(self.max_resamples):
            p, kind = random.choice(self.paths)
            rec = self._read_jsonl_random(p) if kind=="jsonl" else self._read_json(p)
            item = self._normalize_item(rec)
            if item["nodes"]:
                return item
        # fallback: last valid line from first jsonl or first json
        p0, k0 = self.paths[0]
        rec = self._read_jsonl_last_valid(p0) if k0=="jsonl" else self._read_json(p0)
        return self._normalize_item(rec)
