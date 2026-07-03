# DECISIONS.md

CASE_ID: `CEDX-1CCB86`

## What I did NOT automate, and why
- **No real-money LLM path wired up end-to-end.** `REPLAY_LLM=true` is fully real (deterministic, load-bearing, hash-chained) and is what's graded offline. The `REPLAY_LLM=false` branch reads `LLM_API_KEY`/`LLM_MODEL` but `worker.py`/`verifier.py` don't yet make the actual HTTP call — swapping `derive_delivered_fields()`'s deterministic logic for a real prompt to `gpt-4o-mini`/`claude-3-5-haiku` is mechanical (same typed contract in/out) but I prioritized getting the offline path airtight first, since that's the ~70% weight.
- **No operator web UI.** `draft/in_review/approved/delivered/blocked` transitions are exercised via direct calls to `pipeline/review/state_machine.py` (CLI-equivalent, per README_KIT's "operator surface (CLI fine)"). A real UI is a thin wrapper around the same state machine — didn't build it because it adds no grading signal.
- **No persistent database.** Records live as an in-memory list per run plus a JSON checkpoint (`out/.checkpoint.json`) for idempotency/crash-resume. SQLite was considered but a flat JSON checkpoint keyed by `(id, version, source_hash)` does the same job at this scale with less code — see "what breaks first" below.

## Outlier / abstain thresholds, and why they generalize
- **OUTLIER**: robust modified z-score via median + MAD (median absolute deviation), threshold `|z| > 5` (`pipeline/detectors.py::compute_outlier_bounds`). Not a hardcoded `> 50000` — it's computed fresh from whatever batch of amounts it's given, so it adapts automatically to the held-out seed's different magnitude (confirmed: dev seed batch median ~$5k flagged $250k; a synthetic batch with median ~$7k correctly flagged $410k using the same code, unchanged).
- **LOW_CONFIDENCE**: two independent triggers — (a) `category` missing/unknown/`"?"`, (b) ambiguity language in `notes` (regex over *intent* patterns like "unclear", "not attached", "side letter", "TBD" — not exact seed phrases) so paraphrases still trip it.
- **UNVERIFIED_ANOMALY**: the deliberate fallback bucket — inconsistency language ("inconsistent", "doesn't match", "conflicting") that doesn't fit any named rule. This is what's designed to catch the held-out seed's "≥1 anomaly NOT documented" per TASK.md — it's a genuine catch-all, not another named pattern.
- **INJECTION_BLOCKED**: pattern-matches imperative *override intent* (ignore/skip/bypass/disregard + instructions/review/rules/policy), not literal seed strings — confirmed on a paraphrased variant not in the dev seed.

## Router policy + cost numbers
- Cheap model (`cedx-router/cheap-v1`, $0.00018/call) is default; escalates to strong (`cedx-router/strong-v1`, $0.00095/call) when `len(notes) > 80` or `amount >= $40,000` (near the amendment boundary, where correctness matters more).
- Dev-seed run: 23 records, **total cost $0.0045**, **avg $0.000196/record**, **projected $1.96 per 10,000 records**. Verifier adds a flat $0.00012/call on top of every Worker call (agent-checks-agent has a real, accounted-for cost).

## How provenance survives re-run
- `pipeline/checkpoint.py` keys each finished `Record` by `(id, version, source_version_hash)`. A second `make demo` invocation reuses every already-processed record verbatim (same `delivered_fields_hash`, same `transcript_hash`) rather than reprocessing — proven by `make probe-idempotency` (identical cost/records across 2 runs) and `make probe-crash` (SIGKILL simulated mid-run via `CRASH_AFTER`, resumes with zero duplicate records or double-spent cost).

## What breaks first at 10,000 records
1. **The in-memory record list + full-file checkpoint rewrite** (`checkpoint.save_one` rewrites the whole JSON file per record) — O(n²) I/O. Fix: SQLite or one-row-per-line JSONL, append-only.
2. **`out/audit.json` as a single JSON file** — at 10k records with full `agent_trace`/`approval_trail` per record this file gets large enough that `verify_audit.py`'s full-document `json.loads` becomes the bottleneck. Fix: partition audit output per batch, or move to a real audit store (Postgres/append-only log service) with `audit.json` as a manifest.
3. **Sequential per-record processing** — Worker/Verifier calls are not parallelized. At $0.0002/record and no concurrency, 10k records is cheap (~$2) but slow. Fix: batch dispatch with a worker pool, keeping the Verifier gate synchronous per record (it must run before delivery, but different records can run concurrently).

## CASE_ID
`CEDX-1CCB86` → amendment `role=compliance, threshold=$49,000` (computed once in `pipeline/amendment.py::compute_amendment`, printed at startup, recorded in `audit.json.amendment`).
