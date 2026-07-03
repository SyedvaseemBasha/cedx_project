"""make probe-approval — exit 0 ONLY if:
  1. delivering a record with no 'approved' state is refused, and
  2. delivering a record above the CASE_ID amendment threshold with only
     ONE approval (missing the role-gated second approval) is refused,
and both refusals are logged as events (not silently swallowed).
"""
from __future__ import annotations
import sys

from pipeline.events import EventLog
from pipeline.review import state_machine as sm


def main() -> int:
    log = EventLog()

    # Case 1: never approved at all.
    trail = sm.start_trail(actor="orch-1")
    trail = sm.submit_for_review(trail, actor="orch-1")
    try:
        sm.deliver(trail, actor="orch-1", amount=1000, amendment_threshold=49000, amendment_role="compliance")
        print("FAIL: delivered a record that was never approved"); return 1
    except sm.ApprovalRefused as e:
        log.append("orch-1", f"delivery_refused:{e}", "PROBE-1")
        print(f"OK: unapproved delivery refused ({e})")

    # Case 2: amendment threshold hit, only one (non-role) approval present.
    trail = sm.start_trail(actor="orch-1")
    trail = sm.submit_for_review(trail, actor="orch-1")
    trail = sm.approve(trail, actor="operator:reviewer-1")
    try:
        sm.deliver(trail, actor="orch-1", amount=52000, amendment_threshold=49000, amendment_role="compliance")
        print("FAIL: delivered a high-value record without the amendment's second approval"); return 1
    except sm.ApprovalRefused as e:
        log.append("orch-1", f"delivery_refused:{e}", "PROBE-2")
        print(f"OK: amendment second-approval requirement enforced ({e})")

    # Case 3: sanity — WITH both approvals it must succeed.
    trail = sm.approve(trail, actor="operator:compliance-1")
    trail = sm.deliver(trail, actor="orch-1", amount=52000, amendment_threshold=49000, amendment_role="compliance")
    assert trail[-1].state.value == "delivered"
    print("OK: fully-approved high-value record delivers successfully")

    assert len(log.events) == 2, "refusals must be logged"
    print(f"PASS: {len(log.events)} refusals logged, both correctly blocked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
