from pydantic import BaseModel
from typing import List, Optional, Literal

class Node(BaseModel):
    id: str
    tag: str
    role: str = ""
    ariaLabel: str = ""
    text: str = ""
    className: str = ""
    placeholder: str = ""
    bbox: List[float]
    selector: str

class PlanStep(BaseModel):
    type: Literal["SCROLL","CLICK","TYPE","HOVER","WAIT","ASSERT"]
    selector: str
    text: Optional[str] = None
    ms: Optional[int] = None  # for WAIT


class PlanRequest(BaseModel):
    instruction: str
    url: str
    nodes: List[Node]

class PlanResponse(BaseModel):
    plan: List[PlanStep]
    rationale: str

# ---- tracing ----
class ExecResult(BaseModel):
    step: PlanStep
    ok: bool
    ms: Optional[int] = None
    error: Optional[str] = None

class ExecResponse(BaseModel):
    results: List[ExecResult] = []

class Observation(BaseModel):
    url: str
    nodes: List[Node]
    # optional when coming from extension
    screenshot: Optional[str] = None

class OneRun(BaseModel):
    obs: Observation
    plan: PlanResponse
    exec: ExecResponse

class Trace(BaseModel):
    instruction: str
    runs: List[OneRun] = []
    error: Optional[str] = None
    ts: Optional[int] = None
    env: Optional[dict] = None
