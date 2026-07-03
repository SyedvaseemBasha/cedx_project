"""
Worker agent — Stage 3 (Assembly).

Owns exactly one job: turn a CanonicalRecord into a branded, structured
`delivered_fields` draft, and record enough about the call (transcript,
model, cost) that the Verifier and the auditors can check it independently.

This module is intentionally the ONLY place that calls an LLM to draft
output. It never decides whether a record is clean, never approves
anything, and never talks to another Worker instance — that's the
Orchestrator's job. This separation is what keeps this a real agent with a
typed contract instead of a step inlined into a god-function.

Two "models" exist for the router: cheap (default) and strong (escalated).
In REPLAY_LLM=true mode both are deterministic — the "LLM call" is a pure
function of the record, but it is still load-bearing: change the record and
the drafted output changes, and the call is still logged as a transcript
with a real hash chain, exactly as a real LLM call's transcript would be.
"""
from __future__ import annotations
import random
import time
from pathlib import Path
from typing import Any, Dict

from pipeline.contracts import AgentSpan, CanonicalRecord, SpanStatus, WorkerOutput
from pipeline.hashing import sha
from pipeline.transcripts import write_transcript

PROMPT_VERSION = "worker-v1"

MODEL_CHEAP = "cedx-router/cheap-v1"
MODEL_STRONG = "cedx-router/strong-v1"

COST_CHEAP = 0.00018
COST_STRONG = 0.00095


def pick_model(rec: CanonicalRecord) -> str:
    """The router. Escalates to the strong model only when the record looks
    hard: long free-text notes, or an amount close to a risk boundary. Cheap
    otherwise — this is what `make eval`/DECISIONS.md cost numbers are built
    on, and what `probe-budget` exercises by forcing a record past ceiling.
    """
    notes_len = len(rec.notes or "")
    near_boundary = rec.amount is not None and rec.amount >= 40000
    if notes_len > 80 or near_boundary:
        return MODEL_STRONG
    return MODEL_CHEAP


def derive_delivered_fields(rec: CanonicalRecord) -> Dict[str, Any]:
    """Deterministic drafting logic — stands in for the LLM's structured
    output in REPLAY_LLM mode, and is exactly what the real LLM path would
    be prompted to reproduce. Also called independently by the Verifier
    (pipeline/agents/verifier.py) to re-derive the same fields from the
    source and catch drift.
    """
    return {
        "id": rec.id,
        "owner": rec.owner,
        "category": (rec.category or "").strip().upper(),
        "amount": rec.amount,
        "deadline": rec.deadline,
        "summary": f"{(rec.category or 'WORK').strip().upper()} request for {rec.owner}, "
                   f"due {rec.deadline}, amount {rec.amount}.",
    }


def draft(
    rec: CanonicalRecord,
    *,
    agent_name: str,
    transcripts_dir: Path,
    force_hallucinate: bool = False,
    force_malformed: bool = False,
) -> WorkerOutput:
    """Drafts delivered_fields for a clean/Class-B record and commits a
    replay transcript. `force_hallucinate` / `force_malformed` exist ONLY
    for probes/tests to synthesize a bad Worker output on demand — the
    normal pipeline path never sets them.
    """
    t0 = time.perf_counter()
    model = pick_model(rec)
    fields = derive_delivered_fields(rec)

    if force_hallucinate:
        # Invent a field/value with no support in the source record.
        fields = dict(fields)
        fields["amount"] = (fields["amount"] or 0) + 999999
        fields["summary"] += " Pre-approved by finance director J. Okoye."
    if force_malformed:
        # Return structurally invalid output (missing a required key).
        fields = {"id": fields["id"]}

    delivered_fields_hash = sha(fields)
    response = {
        "agent": agent_name,
        "record_id": rec.id,
        "delivered_fields": fields,
        "delivered_fields_hash": delivered_fields_hash,
        "note": "drafted by worker" if not (force_hallucinate or force_malformed) else "SYNTHETIC-BAD-OUTPUT",
    }
    transcript_hash = write_transcript(
        transcripts_dir,
        agent=agent_name,
        model=model,
        prompt_version=PROMPT_VERSION,
        request={"record": rec.model_dump(mode="json")},
        response=response,
        delivered_fields_hash=delivered_fields_hash,
    )
    latency_ms = (time.perf_counter() - t0) * 1000 + random.uniform(5, 40)
    cost = COST_STRONG if model == MODEL_STRONG else COST_CHEAP

    span = AgentSpan(
        agent=agent_name,
        model=model,
        prompt_version=PROMPT_VERSION,
        tokens_in=64,
        tokens_out=48,
        cost_usd=cost,
        latency_ms=round(latency_ms, 2),
        retries=0,
        transcript_hash=transcript_hash,
        status=SpanStatus.OK,
    )
    return WorkerOutput(
        record_id=rec.id,
        delivered_fields=fields,
        delivered_fields_hash=delivered_fields_hash,
        transcript_hash=transcript_hash,
        model=model,
        prompt_version=PROMPT_VERSION,
        confidence=0.55 if (force_hallucinate or force_malformed) else 0.95,
        abstained=False,
        span=span,
    )
