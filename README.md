# Percepta

Small, pragmatic web UI agent. It observes a page, plans simple actions, executes them, and logs a structured trace. Current focus is a rule‑based baseline on TodoMVC (React).

Status: Phase 0.2 (rule-based planner, two-cycle loop, tracing)


## Overview

- Observe → Plan → Act loop driven by a Chrome extension and a local FastAPI server.
- Rule-based planner targets common TodoMVC interactions: add/complete/delete/filter/clear.
- Robust client execution primitives with retries and visual highlights.
- Every run is logged as JSONL under `data/traces/` for visualization and training.


## Project Structure

- `server/`
  - `api.py` — FastAPI app with endpoints: `/plan`, `/replay`, `/trace`.
  - `schemas.py` — Pydantic models for nodes, plans, exec results, and traces.
  - `planner_rulebased.py` — Deterministic planner for TodoMVC and generic fallbacks.
- `UI_EXT/` (Chrome extension, Manifest v3)
  - `content.js` — DOM observation and action execution (SCROLL/CLICK/TYPE/HOVER/WAIT/ASSERT).
  - `background.js` — Orchestrates the 2-cycle loop and posts traces to the server.
  - `popup.html`/`popup.js` — Manual controls for starting a task or replaying a plan.
  - `manifest.json` — Currently injects only on TodoMVC React: `https://todomvc.com/examples/react/dist/*`.
- `tools/`
  - `trace_viewer.py` — Renders bounding boxes for observed nodes over screenshots.
- `training/`
  - `dataset.py` — `UIPlanningDataset` to sample from traces and converted datasets.
  - `smoke_test.py` — Quick validation that a latest daily trace has nodes/actions.
- `data/`
  - `builder_mind2web.py` — Convert Mind2Web raw JSONs into this repo’s trace shape.
  - `traces/` — Daily JSONL traces (`YYYY-MM-DD.jsonl`) and `metrics.jsonl`.


## Quick Start

Prereqs: Python 3.10+, Chrome/Chromium (for the extension).

1) Install Python dependencies

```
# Option A: via requirements.txt
pip install -r requirements.txt

# Option B: install manually
pip install fastapi uvicorn pydantic pillow
# Optional (only if you’ll use training/dataset.py):
# pip install torch
```

2) Run the API server

```
# Using Makefile
make run

# Or directly
uvicorn server.api:app --reload --port 8000
```

3) Load the Chrome extension

- Open Chrome → More Tools → Extensions → enable Developer mode
- Load unpacked → select the `UI_EXT/` folder
- Navigate to TodoMVC (React): https://todomvc.com/examples/react/dist/

4) Run a task

- Click the extension’s icon → in the popup, enter an instruction, e.g.:
  - `Add a todo: Buy milk`
  - `Mark Buy milk as completed`
  - `Delete Buy milk`
- Click “Run”. The extension will:
  - OBSERVE: dump DOM nodes + capture a screenshot
  - PLAN: call `POST /plan` on the local server
  - ACT: execute the returned steps with retries and visual highlights
  - REPLAN once (observe → plan → optional execute)
  - TRACE: write a record under `data/traces/YYYY-MM-DD.jsonl`


## Current Phase (0.2)

- Scope: Single target site (TodoMVC React) with rule-based planner.
- Loop: Two cycles (plan/execute, reobserve, replan, optional execute).
- ML: None; planner is deterministic. Dataset utilities provided for future ML.
- Versioning: Traces include `version: "phase0.2"`.

Planned next: expand rule coverage, add a learned planner (LLM/VLM), relax domain restrictions, and improve UI scraping fidelity.


## How It Works

Pipeline and key functions:

1) Observe (extension)
- `UI_EXT/content.js:dumDOM()` walks the DOM, recording for each element:
  - `tag`, `role`, `ariaLabel`, `text` (trimmed), `className`, `placeholder`
  - `bbox` (x,y,w,h in viewport coordinates)
  - a stable-ish `selector` via `cssPath()`
- Background captures a screenshot via `chrome.tabs.captureVisibleTab` (data URL).

2) Plan (server)
- `POST /plan` → `server/planner_rulebased.py:plan(instruction, url, nodes)` returns a `PlanResponse` with:
  - `plan`: array of steps `{type, selector, text?, ms?}` where `type` ∈ {SCROLL, CLICK, TYPE, HOVER, WAIT, ASSERT}
  - `rationale`: brief reason for the chosen steps
- TodoMVC-specific rules implemented:
  - Add a todo: `Add a todo: <text>` → type into `input.new-todo`
  - Complete: `Mark <text> as completed` → toggle the item’s checkbox
  - Delete: `Delete <text>` → reveal and click the destroy button
  - Filter: `Filter by All|Active|Completed`
  - Clear: `Clear completed`
- Fallback: click first matching button/link by first keyword in the instruction.
- Helper: `short_sel()` prefers `#id` or known selectors like `input.new-todo` when possible.

3) Act (extension)
- `UI_EXT/content.js` exposes primitives with retries and basic safety:
  - `scrollIntoViewBySelector`, `clickBySelector`, `typeBySelector`, `hoverBySelector`, `waitMs`
  - Visual overlays via `highlight()`; toasts for step feedback
  - Robustness: centers target before clicking; for TodoMVC, injects CSS to reveal the hidden `.destroy` button before clicking

4) Trace (extension → server)
- `UI_EXT/background.js` aggregates `{obs, plan, exec}` per cycle into a `Trace` and posts to `POST /trace`.
- Server appends JSONL under `data/traces/YYYY-MM-DD.jsonl` and logs a coarse `ok` in `metrics.jsonl`.


## API

Server (FastAPI) endpoints (default base: `http://127.0.0.1:8000`):

- `POST /plan`
  - Request: `{ instruction: string, url: string, nodes: Node[] }`
  - Response: `{ plan: PlanStep[], rationale: string }`

- `POST /replay`
  - Request: `{ plan: PlanStep[], rationale?: string }` or a `PlanResponse`
  - Response: echoes back a normalized `PlanResponse`

- `POST /trace`
  - Request: `Trace` with `runs: [{ obs, plan, exec }]`, plus optional `env`, `error`, `ts`
  - Response: `{ ok: true, file: <abs path>, uuid }`

Schema highlights (see `server/schemas.py` for full definitions):

```
Node: { id, tag, role, ariaLabel, text, className, placeholder, bbox: [x,y,w,h], selector }
PlanStep: { type: "SCROLL"|"CLICK"|"TYPE"|"HOVER"|"WAIT"|"ASSERT", selector, text?, ms? }
PlanResponse: { plan: PlanStep[], rationale }
ExecResponse: { results: { step, ok, ms?, error? }[] }
Trace: { instruction, runs: { obs, plan, exec }[], env?, error?, ts? }
```


## Replaying Plans

You can execute a specific plan (without replanning) from the popup:

Example payload:

```
{
  "plan": [
    { "type": "SCROLL", "selector": "input.new-todo" },
    { "type": "TYPE",   "selector": "input.new-todo", "text": "Buy milk" }
  ],
  "rationale": "demo"
}
```

Or via curl:

```
curl -X POST http://127.0.0.1:8000/replay \
  -H 'Content-Type: application/json' \
  -d '{"plan":[{"type":"ASSERT","selector":"input.new-todo"}]}'
```


## Tracing & Visualization

- Traces are appended to `data/traces/YYYY-MM-DD.jsonl`. Each line is a self-contained JSON record.
- Quick smoke test of the latest daily trace:

```
# Using Makefile
make smoke

# Or directly
python3 training/smoke_test.py
```

- Visualize node boxes over the screenshot for a saved JSON (must contain `runs[0].obs.screenshot`):

```
# Save one JSON line to a file (example)
tail -n1 data/traces/$(date +%F).jsonl > tools/tmp_trace.json

# Using Makefile (set TRACE and RUN as needed)
make trace TRACE=tools/tmp_trace.json RUN=0

# Or directly
python3 tools/trace_viewer.py tools/tmp_trace.json 0
# Output: tools/tmp_trace.run0.png
```


## Datasets (Optional)

Mind2Web conversion:

```
# Put raw Mind2Web JSONs under data/mind2web/raw/
python3 data/builder_mind2web.py
# Converted files land in data/mind2web/converted/
```

PyTorch dataset usage:

```python
from training.dataset import UIPlanningDataset

ds = UIPlanningDataset([
    'data/traces',                  # daily JSONL traces produced by the extension
    'data/mind2web/converted'       # optional converted JSONs
])
print(len(ds), ds[0])
```


## Troubleshooting

- Server unreachable from extension
  - Ensure `uvicorn server.api:app --port 8000` is running locally.
  - CORS is permissive; both `127.0.0.1` and `localhost` are tried by the extension.
- No actions executed
  - Confirm you are on TodoMVC React (per `manifest.json` match).
  - Some selectors are site-specific; outside TodoMVC, the planner likely returns an empty plan.
- No traces written
  - Check `data/traces/` exists; server creates it on first write.
  - Watch server logs; errors are returned in `/trace` response.


## Development Notes

- Code style: straightforward, minimal dependencies, keep changes focused.
- Planner heuristics live in `server/planner_rulebased.py`; prefer small, precise rules over broad regexes.
- Execution safety in `UI_EXT/content.js`: avoid interacting with invisible/disabled nodes; use retries.
- Extend to other sites by: (a) broadening content script matches in `manifest.json`, and (b) adding planner rules.


## License

TBD.
