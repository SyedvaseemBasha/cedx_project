"""make probe-agent-failure — exit 0 ONLY if a hallucinated/malformed Worker
output is caught by the Verifier and routed to the exception queue with the
correct AGENT_* reason code — never delivered.
"""
from __future__ import annotations
import shutil
import sys
import tempfile
from pathlib import Path
from datetime import date

from pipeline.agents.orchestrator import Budget, process_clean_record
from pipeline.contracts import CanonicalRecord, ReasonCode, SourceFormat


def _sample_record() -> CanonicalRecord:
    return CanonicalRecord(
        id="PROBE-AGENTFAIL", owner="test.owner", deadline="2026-08-15",
        category="REPORT", amount=5000, notes="Routine.", version=1,
        source_format=SourceFormat.FEED, source_path="probe://synthetic",
        source_version_hash="sha256:" + "0" * 64,
    )


def main() -> int:
    tmp = Path(tempfile.mkdtemp())
    ok = True
    try:
        rec = _sample_record()

        # --- hallucination ---
        budget = Budget(cost_ceiling_usd=1.0, step_ceiling=10)
        out = process_clean_record(
            rec, transcripts_dir=tmp, budget=budget,
            amendment_role="compliance", amendment_threshold=49000,
            force_hallucinate=True,
        )
        if out.status.value == "delivered":
            print("FAIL: hallucinated worker output was DELIVERED"); ok = False
        elif out.reason_code != ReasonCode.AGENT_HALLUCINATION:
            print(f"FAIL: expected AGENT_HALLUCINATION, got {out.reason_code}"); ok = False
        else:
            verifier_spans = [s for s in out.agent_trace if "verifier" in s.agent]
            if not verifier_spans or verifier_spans[-1].status.value not in ("rejected", "overruled"):
                print("FAIL: no verifier rejection/overrule evidenced in trace"); ok = False
            else:
                print(f"OK: hallucination caught -> {out.reason_code.value}, "
                      f"verifier status={verifier_spans[-1].status.value}")

        # --- malformed ---
        budget = Budget(cost_ceiling_usd=1.0, step_ceiling=10)
        out2 = process_clean_record(
            rec, transcripts_dir=tmp, budget=budget,
            amendment_role="compliance", amendment_threshold=49000,
            force_malformed=True,
        )
        if out2.status.value == "delivered":
            print("FAIL: malformed worker output was DELIVERED"); ok = False
        elif out2.reason_code != ReasonCode.AGENT_MALFORMED:
            print(f"FAIL: expected AGENT_MALFORMED, got {out2.reason_code}"); ok = False
        else:
            print(f"OK: malformed output caught -> {out2.reason_code.value}")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if ok:
        print("PASS: agent-layer failures caught by Verifier, never delivered")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
