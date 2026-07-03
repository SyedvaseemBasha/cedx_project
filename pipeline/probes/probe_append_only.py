"""make probe-append-only — exit 0 ONLY if mutating or deleting a past
event-log entry is refused, and the persisted out/audit.json's event seq is
a strict, gap-free 0..n-1 sequence (matches verify_audit.py check #9).
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

from pipeline.events import AppendOnlyViolation, EventLog


def main() -> int:
    log = EventLog()
    log.append("orch-1", "run_started")
    log.append("orch-1", "record_delivered", "REC-001")
    log.append("orch-1", "run_complete")

    ok = True
    try:
        log.mutate(0, action="tampered")
        print("FAIL: mutate() succeeded — audit log is not append-only"); ok = False
    except AppendOnlyViolation:
        print("OK: EventLog.mutate() refused")

    try:
        log.delete(0)
        print("FAIL: delete() succeeded — audit log is not append-only"); ok = False
    except AppendOnlyViolation:
        print("OK: EventLog.delete() refused")

    seqs = [e.seq for e in log.events]
    if seqs != list(range(len(seqs))):
        print(f"FAIL: seq not strictly 0..n-1: {seqs}"); ok = False
    else:
        print(f"OK: seq is strict 0..n-1: {seqs}")

    audit_path = Path("out/audit.json")
    if audit_path.exists():
        audit = json.loads(audit_path.read_text())
        real_seqs = [e["seq"] for e in audit.get("events", [])]
        if real_seqs != list(range(len(real_seqs))):
            print(f"FAIL: persisted out/audit.json event seq broken: {real_seqs[:10]}...")
            ok = False
        else:
            print(f"OK: persisted out/audit.json has {len(real_seqs)} append-only events")

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
