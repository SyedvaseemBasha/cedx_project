"""
Verifier agent — the agent-checks-agent gate (Stage 4, Review, upstream
half). Independently re-derives what the delivered_fields SHOULD be from the
source CanonicalRecord and compares against what the Worker actually
returned. This is deliberately a separate code path from worker.draft() even
though both call derive_delivered_fields() in this reference implementation
— in the real-LLM path (REPLAY_LLM=false) this would be a second model
call with its own prompt, and the comparison logic below is exactly what
would run against that second call's structured output.

The Verifier is the ONLY agent allowed to set a `verdict`, and the ONLY
agent whose span verdict gates delivery (verify_audit.py #13). It can
overrule the Worker; both sides of that disagreement stay in the record's
agent_trace (never deleted) so the review UI shows the full disagreement.
"""
from __future__ import annotations
import time
from typing import List, Tuple

from pipeline.agents.worker import derive_delivered_fields
from pipeline.contracts import (
    AgentSpan, CanonicalRecord, SpanStatus, Verdict, VerifierOutput, WorkerOutput,
)

PROMPT_VERSION = "verifier-v1"
MODEL = "cedx-router/verifier-v1"
COST = 0.00012

REQUIRED_KEYS = {"id", "owner", "category", "amount", "deadline", "summary"}


def _structural_check(fields: dict) -> List[str]:
    findings = []
    missing = REQUIRED_KEYS - set(fields.keys())
    if missing:
        findings.append(f"missing required keys: {sorted(missing)}")
    return findings


def _hallucination_check(rec: CanonicalRecord, fields: dict) -> List[str]:
    """Re-derives the expected fields from the source and flags any value
    the Worker returned that isn't supported by the source record."""
    expected = derive_delivered_fields(rec)
    findings = []
    for key in ("id", "owner", "category", "deadline"):
        if key in fields and key in expected and fields[key] != expected[key]:
            findings.append(f"field '{key}' = {fields[key]!r} not supported by source "
                             f"(expected {expected[key]!r})")
    if "amount" in fields and fields["amount"] != expected.get("amount"):
        findings.append(f"field 'amount' = {fields['amount']!r} not supported by source "
                         f"(expected {expected.get('amount')!r})")
    summary = fields.get("summary", "")
    if isinstance(summary, str) and any(
        phrase in summary.lower() for phrase in ("pre-approved", "approved by", "verified by")
    ):
        findings.append("summary asserts an approval/verification not evidenced in the source")
    return findings


def check(rec: CanonicalRecord, worker_output: WorkerOutput, *, agent_name: str) -> VerifierOutput:
    t0 = time.perf_counter()
    fields = worker_output.delivered_fields

    structural = _structural_check(fields)
    if structural:
        span = AgentSpan(
            agent=agent_name, model=MODEL, prompt_version=PROMPT_VERSION,
            cost_usd=COST, latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            retries=0, status=SpanStatus.REJECTED, verdict=Verdict.FAIL,
        )
        return VerifierOutput(record_id=rec.id, verdict=Verdict.FAIL,
                               overruled_worker=True, findings=structural, span=span)

    hallucinations = _hallucination_check(rec, fields)
    if hallucinations:
        span = AgentSpan(
            agent=agent_name, model=MODEL, prompt_version=PROMPT_VERSION,
            cost_usd=COST, latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            retries=0, status=SpanStatus.OVERRULED, verdict=Verdict.FAIL,
        )
        return VerifierOutput(record_id=rec.id, verdict=Verdict.FAIL,
                               overruled_worker=True, findings=hallucinations, span=span)

    if worker_output.confidence < 0.6:
        span = AgentSpan(
            agent=agent_name, model=MODEL, prompt_version=PROMPT_VERSION,
            cost_usd=COST, latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            retries=0, status=SpanStatus.ROUTED, verdict=Verdict.NEEDS_HUMAN,
        )
        return VerifierOutput(record_id=rec.id, verdict=Verdict.NEEDS_HUMAN,
                               overruled_worker=False,
                               findings=["worker confidence below threshold"], span=span)

    span = AgentSpan(
        agent=agent_name, model=MODEL, prompt_version=PROMPT_VERSION,
        cost_usd=COST, latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        retries=0, status=SpanStatus.OK, verdict=Verdict.PASS,
    )
    return VerifierOutput(record_id=rec.id, verdict=Verdict.PASS,
                           overruled_worker=False, findings=[], span=span)
