"""make probe-idempotency — exit 0 ONLY if running the pipeline twice against
the same seed produces identical business outcomes (same record count,
statuses, reason codes, delivered_fields/hashes) — no duplicates, no drift —
even though timestamps/latency naturally differ between runs.
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path


def _structural(records):
    """Strips volatile fields (timestamps, latency, retries-that-don't-matter)
    so two honest runs compare equal even though wall-clock varies."""
    out = []
    for r in sorted(records, key=lambda r: (r["id"], r["version"])):
        out.append({
            "id": r["id"], "version": r["version"], "status": r["status"],
            "reason_code": r.get("reason_code"), "reason_class": r.get("reason_class"),
            "delivered_fields": r.get("delivered_fields"),
            "delivered_fields_hash": r.get("delivered_fields_hash"),
            "n_agent_trace": len(r.get("agent_trace", [])),
        })
    return out


def main() -> int:
    env = dict(os.environ)
    env.setdefault("CASE_ID", "CEDX-1CCB86")
    env.setdefault("PIPELINE_NOW", "2026-06-26")
    env.setdefault("SEED_DIR", "seed")
    env.setdefault("OUT_DIR", "out")
    env.setdefault("TRANSCRIPTS_DIR", "transcripts")
    env["PYTHONPATH"] = "."

    subprocess.run([sys.executable, "-m", "pipeline.run"], env=env, check=True,
                    stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    audit1 = json.loads(Path(env["OUT_DIR"], "audit.json").read_text())
    s1 = _structural(audit1["records"])

    subprocess.run([sys.executable, "-m", "pipeline.run"], env=env, check=True,
                    stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    audit2 = json.loads(Path(env["OUT_DIR"], "audit.json").read_text())
    s2 = _structural(audit2["records"])

    if len(audit2["records"]) != len(audit1["records"]):
        print(f"FAIL: record count changed on rerun: {len(audit1['records'])} -> {len(audit2['records'])}")
        return 1
    if s1 != s2:
        print("FAIL: structural drift between run 1 and run 2")
        for a, b in zip(s1, s2):
            if a != b:
                print(f"  DIFF: {a}  !=  {b}")
        return 1

    print(f"OK: {len(audit1['records'])} records identical across 2 runs "
          f"(cost run1=${audit1['cost']['total_usd']}, run2=${audit2['cost']['total_usd']})")
    print("PASS: idempotent, no duplicates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
