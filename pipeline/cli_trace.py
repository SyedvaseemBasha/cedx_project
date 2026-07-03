"""`make trace ID=<id>` — reads out/audit.json alone (no re-run) and prints
one record's full agent decision path: which agent ran, model, cost,
retries, Verifier verdict, and where it ended up."""
from __future__ import annotations
import json
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print("usage: cli_trace.py <ID> [audit_path]"); return 2
    rid = sys.argv[1]
    audit_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("out/audit.json")
    audit = json.loads(audit_path.read_text())
    rec = next((r for r in audit["records"] if r["id"] == rid), None)
    if rec is None:
        print(f"FAIL: no record {rid} in {audit_path}"); return 1

    print(f"Record {rid}  status={rec['status']}  reason_code={rec.get('reason_code')}  "
          f"class={rec.get('reason_class')}")
    print("agent_trace:")
    for i, span in enumerate(rec.get("agent_trace", [])):
        print(f"  [{i}] agent={span['agent']:<14} model={span.get('model')}  "
              f"status={span['status']:<10} verdict={span.get('verdict')}  "
              f"cost=${span.get('cost_usd') or 0:.5f}  latency={span.get('latency_ms')}ms  "
              f"retries={span.get('retries')}")
    print("approval_trail:")
    for step in rec.get("approval_trail", []):
        print(f"  {step['state']:<18} actor={step['actor']:<24} ts={step['ts']}"
              + (f"  reason={step.get('reason')}" if step.get("reason") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
