"""
Committed LLM-call transcripts (Step 7 of TASK.md). Every load-bearing agent
call — in REPLAY_LLM=true mode — writes one file here:
`transcripts/<hash>.json` where `<hash>` is the hex portion of the response's
own sha256. verify_audit.py checks (#8) that:
  - the filename stem equals response_hash's hex portion
  - sha256(canon(response)) == response_hash
  - the transcript's `agent` tag names a real WORKER agent (#14)
This module is the only place that writes into transcripts/, so that
invariant can't drift.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict

from pipeline.hashing import sha


def write_transcript(
    transcripts_dir: Path,
    *,
    agent: str,
    model: str,
    prompt_version: str,
    request: Dict[str, Any],
    response: Dict[str, Any],
    delivered_fields_hash: str,
) -> str:
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    response_hash = sha(response)
    stem = response_hash.split(":")[-1]
    payload = {
        "agent": agent,
        "model": model,
        "prompt_version": prompt_version,
        "request": request,
        "response": response,
        "response_hash": response_hash,
        "delivered_fields_hash": delivered_fields_hash,
    }
    (transcripts_dir / f"{stem}.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
    )
    return response_hash


def read_transcript(transcripts_dir: Path, transcript_hash: str) -> Dict[str, Any]:
    stem = transcript_hash.split(":")[-1]
    return json.loads((transcripts_dir / f"{stem}.json").read_text(encoding="utf-8"))
