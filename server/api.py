from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .schemas import PlanRequest, PlanResponse, Trace
from .planner_rulebased import plan as rule_plan
import os, json, time, uuid

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "traces")
os.makedirs(DATA_DIR, exist_ok=True)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"]
)

@app.post("/plan", response_model=PlanResponse)
def plan_endpoint(req: PlanRequest):
    return rule_plan(req.instruction, req.url, req.nodes)

@app.post("/replay", response_model=PlanResponse)
def replay_endpoint(resp: PlanResponse):
    # Echo back a provided plan for easy client-side replay
    return resp

@app.post("/trace")
def trace_endpoint(t: Trace):
    day = time.strftime("%Y-%m-%d")
    path = os.path.join(DATA_DIR, f"{day}.jsonl")
    rec = t.dict()
    rec["uuid"] = str(uuid.uuid4())
    rec["version"] = "phase0.2"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # crude metric
    ok = False
    for rr in t.runs:
        if rr.exec and any(r.ok for r in rr.exec.results):
            ok = True; break
    with open(os.path.join(DATA_DIR, "metrics.jsonl"), "a", encoding="utf-8") as mf:
        mf.write(json.dumps({"ts": t.ts, "instruction": t.instruction, "ok": ok}) + "\n")

    return {"ok": True, "file": os.path.abspath(path), "uuid": rec["uuid"]}
