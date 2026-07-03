"""
Stage 5 — Delivery: assembles the branded output package and the
append-only audit.json bundle that verify_audit.py grades.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from pipeline.contracts import AgentDef, Record
from pipeline.events import EventLog
from pipeline.hashing import sha


def build_cost_summary(records: List[Record]) -> dict:
    total = 0.0
    latencies = []
    for r in records:
        for span in r.agent_trace:
            if span.cost_usd:
                total += span.cost_usd
            if span.latency_ms:
                latencies.append(span.latency_ms)
    n = max(len(records), 1)
    latencies.sort()
    p95 = latencies[int(0.95 * (len(latencies) - 1))] if latencies else 0.0
    return {
        "total_usd": round(total, 6),
        "records": len(records),
        "avg_usd_per_record": round(total / n, 6),
        "p95_latency_ms": round(p95, 2),
        "projected_usd_per_10k": round((total / n) * 10000, 2),
    }


def build_branded_package(records: List[Record], case_id: str) -> dict:
    delivered = [r for r in records if r.status.value == "delivered"]
    return {
        "case_id": case_id,
        "package": "CEDX Tiny Fleet — Governed Work-Request Delivery",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "delivered_count": len(delivered),
        "items": [
            {"id": r.id, "fields": r.delivered_fields, "fields_hash": r.delivered_fields_hash}
            for r in delivered
        ],
    }


def build_audit(
    *,
    case_id: str,
    seed_dir: str,
    pipeline_now: str,
    amendment_role: str,
    amendment_threshold: float,
    agents: List[AgentDef],
    records: List[Record],
    event_log: EventLog,
    branded_package: dict,
) -> dict:
    cost = build_cost_summary(records)
    audit = {
        "case_id": case_id,
        "pipeline_version": "tiny-cedx-fleet-v2.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed_dir": seed_dir,
        "pipeline_now": pipeline_now,
        "amendment": {"role": amendment_role, "threshold": amendment_threshold},
        "agents": [a.model_dump(mode="json") for a in agents],
        "cost": cost,
        "records": [r.model_dump(mode="json") for r in records],
        "events": [e.model_dump(mode="json") for e in event_log.events],
    }
    # output_package_hash covers the branded package, not the audit bundle
    # itself (that would be circular) — proves the package matches what was
    # actually delivered.
    audit["output_package_hash"] = sha(branded_package)
    return audit


def write_outputs(out_dir: Path, audit: dict, branded_package: dict, records: List[Record]):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True), encoding="utf-8")
    (out_dir / "branded_package.json").write_text(
        json.dumps(branded_package, indent=2, sort_keys=True), encoding="utf-8"
    )
    exceptions = [r.model_dump(mode="json") for r in records if r.status.value == "exception"]
    (out_dir / "exception_queue.json").write_text(
        json.dumps(exceptions, indent=2, sort_keys=True), encoding="utf-8"
    )
