"""
Per-record checkpoint. After each record finishes processing (delivered,
exception, or superseded) its full Record is appended here. On the next
run — whether that's a deliberate re-run (idempotency) or a resume after a
SIGKILL mid-pipeline (crash-recovery) — any id already checkpointed is
loaded from disk instead of reprocessed, so Worker/Verifier never run twice
for the same (id, version, source_hash) and no duplicate cost/events are
produced.

Keyed by (id, version, source_version_hash) so a genuinely new version of a
record (different source bytes) is NOT treated as already-done.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Dict

from pipeline.contracts import Record

CHECKPOINT_NAME = ".checkpoint.json"


def _key(rid: str, version: int, source_hash: str) -> str:
    return f"{rid}::{version}::{source_hash}"


def load(out_dir: Path) -> Dict[str, dict]:
    p = out_dir / CHECKPOINT_NAME
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_one(out_dir: Path, rid: str, version: int, source_hash: str, record: Record) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    data = load(out_dir)
    data[_key(rid, version, source_hash)] = record.model_dump(mode="json")
    (out_dir / CHECKPOINT_NAME).write_text(json.dumps(data), encoding="utf-8")


def get(out_dir: Path, rid: str, version: int, source_hash: str):
    data = load(out_dir)
    raw = data.get(_key(rid, version, source_hash))
    return Record.model_validate(raw) if raw is not None else None


def clear(out_dir: Path) -> None:
    p = out_dir / CHECKPOINT_NAME
    if p.exists():
        p.unlink()
