import json, os, glob
from pathlib import Path

IN_DIR = Path(__file__).resolve().parents[1] / "data" / "mind2web" / "raw"
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "mind2web" / "converted"
OUT_DIR.mkdir(parents=True, exist_ok=True)

def convert_one(src_path):
  rec = json.loads(open(src_path, "r", encoding="utf-8").read())
  out = {
    "instruction": rec["instruction"],
    "runs": [{
      "obs": {
        "url": rec.get("url",""),
        "screenshot_path": rec.get("screenshot_path",""),
        "nodes": [{
          "id": n["id"],
          "tag": n.get("tag",""),
          "role": n.get("role",""),
          "ariaLabel": n.get("ariaLabel",""),
          "text": n.get("text",""),
          "className": n.get("className",""),
          "placeholder": n.get("placeholder",""),
          "bbox": n["bbox"],
          "selector": n["selector"]
        } for n in rec["nodes"]]
      },
      "plan": {"plan": rec.get("gold_actions", []), "rationale": "mind2web"},
      "exec": {"results": []}
    }]
  }
  return out

def main():
  for p in glob.glob(str(IN_DIR / "*.json")):
    out = convert_one(p)
    dst = OUT_DIR / os.path.basename(p)
    with open(dst, "w", encoding="utf-8") as f:
      json.dump(out, f, ensure_ascii=False)
    print("wrote", dst)

if __name__ == "__main__":
  main()
