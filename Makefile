SEED_DIR ?= seed
OUT_DIR ?= out
TRANSCRIPTS_DIR ?= transcripts
export SEED_DIR OUT_DIR TRANSCRIPTS_DIR
export PYTHONPATH := .

.PHONY: demo verify trace eval replay probe-approval probe-agent-failure probe-budget \
        probe-append-only probe-idempotency probe-crash probe-all clean

demo:
	python3 -m pipeline.run

verify:
	python3 verify_audit.py --audit $(OUT_DIR)/audit.json --transcripts $(TRANSCRIPTS_DIR) --schema audit.schema.json

trace:
	python3 pipeline/cli_trace.py $(ID) $(OUT_DIR)/audit.json

eval:
	python3 pipeline/eval.py

replay:
	python3 pipeline/cli_replay.py $(ID) $(OUT_DIR)/audit.json $(TRANSCRIPTS_DIR)

probe-approval:
	python3 pipeline/probes/probe_approval.py

probe-agent-failure:
	python3 pipeline/probes/probe_agent_failure.py

probe-budget:
	python3 pipeline/probes/probe_budget.py

probe-append-only:
	python3 pipeline/probes/probe_append_only.py

probe-idempotency:
	python3 pipeline/probes/probe_idempotency.py

probe-crash:
	python3 pipeline/probes/probe_crash.py

probe-all: probe-approval probe-agent-failure probe-budget probe-append-only probe-idempotency probe-crash
	@echo "ALL PROBES PASSED"

clean:
	rm -rf $(OUT_DIR) $(TRANSCRIPTS_DIR)/*.json
