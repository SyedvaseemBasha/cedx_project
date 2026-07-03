# SCOPE — pushed during the live call (tracer checkpoint)

- **Candidate name:** <fill in>
- **CASE_ID (assigned live):** CEDX-1CCB86
- **Industry chosen:** Generic governed work-request intake/delivery (domain-agnostic per TASK.md Step 1)
- **Tier:** reference/dev-tier
- **Stack / language:** Python 3.11, pydantic, pypdf, jsonschema

## Amendment (computed from CASE_ID)
```
H = sha256("CEDX-1CCB86") = 1ccb86...
role R      = compliance
threshold T = 49000
```
- **My role R:** compliance
- **My threshold T:** 49000

## What I will build (the 5 governed stages)
- [x] Sources/Intake (parse feed.json + inbox PDF/email)
- [x] Orchestration (declarative normalize + exception queue, all reason codes)
- [x] Assembly (LLM structured output + abstain path)
- [x] Review (operator surface + approval state machine + CASE_ID amendment)
- [x] Delivery (branded package + append-only audit + replay)

## What I will deliberately NOT build (and why)
- Real REPLAY_LLM=false HTTP call — see DECISIONS.md
- Operator web UI — CLI/state-machine calls are sufficient per README_KIT
- SQLite persistence — JSON checkpoint is sufficient at this scale, documented as the first thing to change at 10k records
