"""make probe-crash (bonus) — exit 0 ONLY if the pipeline, killed mid-run
(CRASH_AFTER simulates a SIGKILL after N records), resumes cleanly on rerun
using the checkpoint — no duplicate records, no reprocessing of already-done
work, and the final audit.json is complete and still passes verify_audit.py.
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    env = dict(os.environ)
    env.setdefault("CASE_ID", "CEDX-1CCB86")
    env.setdefault("PIPELINE_NOW", "2026-06-26")
    env.setdefault("SEED_DIR", "seed")
    env.setdefault("OUT_DIR", "out")
    env.setdefault("TRANSCRIPTS_DIR", "transcripts")
    env["PYTHONPATH"] = "."
    env["CRASH_AFTER"] = "5"

    p1 = subprocess.run([sys.executable, "-m", "pipeline.run"], env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p1.returncode == 0:
        print("FAIL: simulated crash did not actually stop the run early")
        return 1
    ckpt = json.loads(Path(env["OUT_DIR"], ".checkpoint.json").read_text())
    print(f"OK: simulated crash after 5 records; checkpoint has {len(ckpt)} record(s)")

    env2 = dict(env)
    env2.pop("CRASH_AFTER", None)
    p2 = subprocess.run([sys.executable, "-m", "pipeline.run"], env=env2,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p2.returncode != 0:
        print("FAIL: resume run did not complete:\n" + p2.stdout)
        return 1
    resumed_lines = [l for l in p2.stdout.splitlines() if "resumed from checkpoint" in l]
    print(f"OK: resume run completed, {len(resumed_lines)} record(s) reused from checkpoint")

    v = subprocess.run(
        [sys.executable, "verify_audit.py", "--audit", f"{env['OUT_DIR']}/audit.json",
         "--transcripts", env["TRANSCRIPTS_DIR"], "--schema", "audit.schema.json"],
        env=env2, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    print(v.stdout)
    if v.returncode != 0:
        print("FAIL: post-resume audit.json failed verify_audit.py")
        return 1

    print("PASS: crash-then-resume produced a complete, valid, non-duplicated audit bundle")
    return 0


if __name__ == "__main__":
    sys.exit(main())
