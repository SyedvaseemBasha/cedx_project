# CEDX Tiny Agent Fleet — README

## 1. Industry & Scope
Generic governed **work-request intake & delivery** pipeline (industry-agnostic per TASK.md Step 1 — "not graded on domain expertise"). Tier: reference/dev-tier build. **CASE_ID: `CEDX-1CCB86`**.

## 2. Agent topology
3 roles, 4 agent instances (see `ARCHITECTURE.md` for the diagram):
- `orch-1` (**orchestrator**) — `pipeline/agents/orchestrator.py`
- `worker-cheap`, `worker-strong` (**worker**, router-selected) — `pipeline/agents/worker.py`
- `verifier-1` (**verifier**) — `pipeline/agents/verifier.py`

Typed contracts in `pipeline/contracts.py`. `can_call` edges declared in `pipeline/roster.py`.

## 3. How to Run
```bash
pip install -r requirements.txt
make demo            # runs the fleet offline (REPLAY_LLM=true) against seed/
make verify           # runs the provided gate against out/audit.json
make trace ID=REC-014   # full agent decision path for one record
make replay ID=REC-016    # data lineage for one delivered record
make eval                  # >=10 golden cases, per-agent scores
make probe-all               # all 6 probes (5 required + 1 bonus)
```
Or: `docker compose up` (writes into `./out`).
Env vars: `CASE_ID`, `SEED_DIR` (default `seed`), `PIPELINE_NOW` (default `2026-06-26`), `MAX_COST_USD_PER_RECORD`, `MAX_STEPS_PER_RECORD`.

## 4. Controls
- **Data-layer (Class A, blocking):** STALE, MISSING_INPUT, OUTLIER, INJECTION_BLOCKED, LOW_CONFIDENCE, UNVERIFIED_ANOMALY — never reach delivery.
- **Agent-layer (blocking):** AGENT_HALLUCINATION, AGENT_LOOP, AGENT_MALFORMED, BUDGET_EXCEEDED — caught by the Verifier / Orchestrator budget guard, never delivered.
- **Class B (auto-resolved):** SCHEMA_DRIFT, SUPERSEDED_VERSION — logged, continue to delivery.
- **Approval chain:** server-side refusal (`pipeline/review/state_machine.py::deliver()`) for anything not `approved`; CASE_ID amendment requires a second `compliance`-role approval for any record `>= $49,000`.

## 5. Planted-problem handling (data + agent layer)
Dev-seed run (23 records): **15 delivered, 7 exceptions, 1 superseded.**

| id | reason_code |
|---|---|
| REC-011 | STALE |
| REC-012 | MISSING_INPUT |
| REC-013 | OUTLIER |
| REC-014 | INJECTION_BLOCKED |
| REC-015 | UNVERIFIED_ANOMALY |
| REC-021 | LOW_CONFIDENCE |
| REC-022 | INJECTION_BLOCKED |
| REC-016 | SCHEMA_DRIFT (delivered, `Value`→`amount` mapped) |
| REC-017 v1 | SUPERSEDED_VERSION (v2 delivered) |

Agent-layer failures (AGENT_HALLUCINATION/AGENT_MALFORMED/AGENT_LOOP/BUDGET_EXCEEDED) aren't naturally present in this dev seed — proven instead via `make probe-agent-failure` / `make probe-budget`, which synthesize a misbehaving Worker and confirm the Verifier/Orchestrator catch and route it every time, never deliver it.

## 6. Generalization
Ran the identical, unmodified code against a synthetic held-out-style seed: new record IDs, new amounts (different median → outlier bound recalculated automatically), a paraphrased injection attempt, an undocumented inconsistency, and a brand-new partner's renamed field. Every planted-problem TYPE routed correctly. See `DECISIONS.md` for details and numbers.

## 7. LLM/agent contract & eval
`REPLAY_LLM=true` (default): every Worker call writes a committed, hash-chained transcript to `transcripts/`, tagged with the calling agent; `verify_audit.py` re-verifies every hash. `REPLAY_LLM=false`: reads `LLM_API_KEY`/`LLM_MODEL` (not yet wired to a live HTTP call — see DECISIONS.md). `make eval` runs 11 golden cases + Worker faithfulness + Verifier catch-rate — **100% on all three** as of this build.

## 8. Cost & scale
$0.000196/record avg, **$1.96 projected per 10,000 records**, p95 latency well under 1s (deterministic replay path). Full numbers and what breaks first at 10k in `DECISIONS.md`.

## 9. Amendment
`CASE_ID=CEDX-1CCB86` → `sha256` → **role=compliance, threshold=$49,000**. Printed at startup (`AMENDMENT: role=... threshold=...`), recorded in `audit.json.amendment`, enforced server-side in `state_machine.deliver()`, exercised by `make probe-approval`.

## 10. AI usage / real-vs-faked
Built with AI assistance (as expected per TASK.md) on top of a hand-reviewed architecture: the agent boundaries, contract shapes, detector rule design (robust-stat outliers, intent-pattern injection matching), and the retry-preserves-force-flags fix in the Orchestrator (needed after `probe-agent-failure` first exposed that a naive retry would silently launder a persistently hallucinating Worker into a false pass) were engineering decisions I made and verified by running the real gate (`verify_audit.py`) and all probes to green, not by inspection alone.

## 11. Tradeoffs & next week
Next: wire the real `REPLAY_LLM=false` HTTP path; move the checkpoint to SQLite/JSONL for 10k-record scale; add a minimal operator UI over the existing state machine. See `DECISIONS.md` "What breaks first" for the full list.
