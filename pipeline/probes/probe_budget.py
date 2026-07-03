"""make probe-budget — exit 0 ONLY if a record whose processing would exceed
the per-record cost/step ceiling raises BUDGET_EXCEEDED and is routed to the
exception queue — never silently overspent (i.e. never delivered while
having exceeded the ceiling).
"""
from __future__ import annotations
import shutil
import sys
import tempfile
from pathlib import Path

from pipeline.agents.orchestrator import Budget, process_clean_record
from pipeline.contracts import CanonicalRecord, ReasonCode, SourceFormat


def main() -> int:
    tmp = Path(tempfile.mkdtemp())
    try:
        rec = CanonicalRecord(
            id="PROBE-BUDGET", owner="test.owner", deadline="2026-08-15",
            category="REPORT", amount=41000,  # near the router's escalation boundary -> strong model, higher cost
            notes="Needs the strong model due to complexity " * 3,  # long notes also escalate
            version=1, source_format=SourceFormat.FEED, source_path="probe://synthetic",
            source_version_hash="sha256:" + "1" * 64,
        )
        # Ceiling set below even a single strong-model worker call's cost.
        budget = Budget(cost_ceiling_usd=0.0001, step_ceiling=10)
        out = process_clean_record(
            rec, transcripts_dir=tmp, budget=budget,
            amendment_role="compliance", amendment_threshold=49000,
        )
        if out.status.value == "delivered":
            print("FAIL: record exceeding cost ceiling was DELIVERED (silent overspend)")
            return 1
        if out.reason_code != ReasonCode.BUDGET_EXCEEDED:
            print(f"FAIL: expected BUDGET_EXCEEDED, got {out.status.value}/{out.reason_code}")
            return 1
        print(f"OK: cost ceiling enforced -> {out.status.value}/{out.reason_code.value}")

        # Step-ceiling variant: plenty of $ budget but only 1 step allowed,
        # which even a single worker+verifier pair exceeds.
        budget2 = Budget(cost_ceiling_usd=1.0, step_ceiling=1)
        out2 = process_clean_record(
            rec, transcripts_dir=tmp, budget=budget2,
            amendment_role="compliance", amendment_threshold=49000,
        )
        if out2.status.value == "delivered":
            print("FAIL: record exceeding step ceiling was DELIVERED")
            return 1
        print(f"OK: step ceiling enforced -> {out2.status.value}/{out2.reason_code}")

        print("PASS: budget ceilings enforced, no silent overspend")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
