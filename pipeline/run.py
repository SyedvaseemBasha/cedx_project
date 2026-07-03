"""
`make demo` entrypoint. Runs the full 5-stage governed pipeline as a real
3-agent fleet against $SEED_DIR, offline (REPLAY_LLM=true by default),
and writes out/audit.json + out/branded_package.json + out/exception_queue.json.
"""
from __future__ import annotations
import os
import sys
from datetime import date, datetime
from pathlib import Path

from pipeline import checkpoint, detectors, intake, roster
from pipeline.agents.orchestrator import Budget, process_clean_record, route_exception, route_superseded
from pipeline.amendment import compute_amendment
from pipeline.contracts import ReasonCode
from pipeline.delivery.audit import build_audit, build_branded_package, write_outputs
from pipeline.events import EventLog


def _env_date(name: str, default: str) -> date:
    raw = os.environ.get(name, default)
    return datetime.strptime(raw, "%Y-%m-%d").date()


def run(seed_dir: Path, out_dir: Path, transcripts_dir: Path) -> dict:
    case_id = os.environ.get("CASE_ID", "CEDX-XXXX")
    pipeline_now = os.environ.get("PIPELINE_NOW", "2026-06-26")
    now = _env_date("PIPELINE_NOW", "2026-06-26")
    max_cost = float(os.environ.get("MAX_COST_USD_PER_RECORD", "0.01"))
    max_steps = int(os.environ.get("MAX_STEPS_PER_RECORD", "4"))

    role, threshold = compute_amendment(case_id)
    print(f"AMENDMENT: role={role} threshold={threshold}")

    events = EventLog()
    events.append("system", "run_started", None)

    print(f"[intake] parsing {seed_dir} ...")
    raw_records = intake.load_all(seed_dir)
    print(f"[intake] loaded {len(raw_records)} records")
    events.append(roster.ORCHESTRATOR, "intake_complete", None)

    by_id = detectors.resolve_versions(raw_records)
    amounts = [r.amount for recs in by_id.values() for r in recs if r.amount is not None]
    outlier_bounds = detectors.compute_outlier_bounds(amounts)
    print(f"[orchestration] outlier bounds (robust MAD): {outlier_bounds}")

    crash_after = os.environ.get("CRASH_AFTER")
    crash_after = int(crash_after) if crash_after else None
    resumed = 0

    out_records = []
    print("[orchestration] classifying + dispatching records ...")
    for i, (rid, versions) in enumerate(sorted(by_id.items())):
        latest = versions[-1]
        for older in versions[:-1]:
            cached = checkpoint.get(out_dir, older.id, older.version, older.source_version_hash)
            sup = cached if cached is not None else route_superseded(older)
            checkpoint.save_one(out_dir, older.id, older.version, older.source_version_hash, sup)
            out_records.append(sup)
            events.append(roster.ORCHESTRATOR, "record_superseded", older.id)

        cached = checkpoint.get(out_dir, latest.id, latest.version, latest.source_version_hash)
        if cached is not None:
            rec_out = cached
            resumed += 1
        else:
            class_b_code = None
            reason_class = None
            if latest.raw_field_names:
                class_b_code = ReasonCode.SCHEMA_DRIFT
                reason_class = "B"
                events.append(roster.ORCHESTRATOR, f"schema_drift_mapped:{latest.raw_field_names}", latest.id)

            class_a = detectors.classify_data_layer(latest, now, outlier_bounds)
            if class_a is not None:
                rec_out = route_exception(latest, class_a, "A")
            else:
                budget = Budget(cost_ceiling_usd=max_cost, step_ceiling=max_steps)
                rec_out = process_clean_record(
                    latest, transcripts_dir=transcripts_dir, budget=budget,
                    amendment_role=role, amendment_threshold=threshold,
                    reason_class=reason_class, class_b_code=class_b_code,
                )
            checkpoint.save_one(out_dir, latest.id, latest.version, latest.source_version_hash, rec_out)

        events.append(roster.ORCHESTRATOR,
                      "delivered" if rec_out.status.value == "delivered" else f"exception:{rec_out.reason_code}",
                      latest.id)
        out_records.append(rec_out)
        print(f"  {latest.id}: {rec_out.status.value}"
              + (f" ({rec_out.reason_code.value})" if rec_out.reason_code else "")
              + ("  [resumed from checkpoint]" if cached is not None else ""))

        if crash_after is not None and (i + 1) >= crash_after:
            print(f"[SIMULATED CRASH] stopping after {i + 1} records (CRASH_AFTER={crash_after})")
            sys.exit(137)  # mimic SIGKILL exit code

    if resumed:
        print(f"[orchestration] resumed {resumed} record(s) from checkpoint (no reprocessing, no dup cost)")

    delivered = [r for r in out_records if r.status.value == "delivered"]
    exceptions = [r for r in out_records if r.status.value == "exception"]
    print(f"[review] {len(delivered)} delivered, {len(exceptions)} exceptions, "
          f"{len(out_records) - len(delivered) - len(exceptions)} superseded")

    branded_package = build_branded_package(out_records, case_id)
    agents = roster.build_roster()
    audit = build_audit(
        case_id=case_id, seed_dir=str(seed_dir), pipeline_now=pipeline_now,
        amendment_role=role, amendment_threshold=threshold,
        agents=agents, records=out_records, event_log=events,
        branded_package=branded_package,
    )
    events.append(roster.ORCHESTRATOR, "run_complete", None)
    audit["events"] = [e.model_dump(mode="json") for e in events.events]

    write_outputs(out_dir, audit, branded_package, out_records)
    print(f"[delivery] wrote {out_dir}/audit.json, branded_package.json, exception_queue.json")
    print(f"[delivery] cost.total_usd=${audit['cost']['total_usd']:.5f}  "
          f"projected/10k=${audit['cost']['projected_usd_per_10k']:.2f}")
    return audit


def main():
    seed_dir = Path(os.environ.get("SEED_DIR", "seed"))
    out_dir = Path(os.environ.get("OUT_DIR", "out"))
    transcripts_dir = Path(os.environ.get("TRANSCRIPTS_DIR", "transcripts"))
    run(seed_dir, out_dir, transcripts_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
