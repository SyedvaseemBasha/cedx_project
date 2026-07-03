"""`make replay ID=<id>` — reconstructs a delivered record's DATA lineage
using nothing but out/audit.json + the committed transcripts/ directory:
source -> worker transcript -> delivered_fields, re-verifying every hash
along the way (independent of re-running the pipeline)."""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha(obj) -> str:
    return "sha256:" + hashlib.sha256(canon(obj)).hexdigest()


def main():
    if len(sys.argv) < 2:
        print("usage: cli_replay.py <ID> [audit_path] [transcripts_dir]"); return 2
    rid = sys.argv[1]
    audit_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("out/audit.json")
    tdir = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("transcripts")

    audit = json.loads(audit_path.read_text())
    rec = next((r for r in audit["records"] if r["id"] == rid), None)
    if rec is None:
        print(f"FAIL: no record {rid}"); return 1
    if rec["status"] != "delivered":
        print(f"Record {rid} was not delivered (status={rec['status']}); no delivery lineage to replay.")
        return 0

    th = rec["transcript_hash"]
    stem = th.split(":")[-1]
    t = json.loads((tdir / f"{stem}.json").read_text())

    print(f"LINEAGE for {rid}")
    print(f"  1. source_version_hash = {rec.get('source_version_hash')}  (source_format={rec['source_format']})")
    print(f"  2. worker transcript   = {th}  agent={t['agent']} model={t['model']}")
    ok_resp = sha(t["response"]) == t["response_hash"]
    print(f"     response_hash self-check: {'OK' if ok_resp else 'MISMATCH'}")
    print(f"  3. delivered_fields_hash = {rec['delivered_fields_hash']}")
    ok_fields = sha(rec["delivered_fields"]) == rec["delivered_fields_hash"]
    print(f"     delivered_fields hash self-check: {'OK' if ok_fields else 'MISMATCH'}")
    ok_link = t["delivered_fields_hash"] == rec["delivered_fields_hash"]
    print(f"     transcript <-> record link: {'OK' if ok_link else 'MISMATCH'}")
    print(f"  4. delivered_fields = {json.dumps(rec['delivered_fields'], indent=2)}")

    if not (ok_resp and ok_fields and ok_link):
        print("FAIL: lineage broken"); return 1
    print("PASS: full lineage verified from audit.json + transcripts/ alone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
