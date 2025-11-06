.PHONY: run smoke trace convert-m2w install

PY?=python3
PORT?=8000
TRACE?=tools/tmp_trace.json
RUN?=0

install:
	$(PY) -m pip install -r requirements.txt

run:
	uvicorn server.api:app --reload --port $(PORT)

smoke:
	$(PY) training/smoke_test.py

trace:
	$(PY) tools/trace_viewer.py $(TRACE) $(RUN)

convert-m2w:
	$(PY) data/builder_mind2web.py

