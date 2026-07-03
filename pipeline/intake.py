"""
Stage 1 — Intake.

Parses both source formats (feed.json + inbox/*.eml + inbox/*.pdf) into one
CanonicalRecord shape, persisted (see pipeline/store.py) rather than kept as
an in-memory-only array. Field-name variants (e.g. "Value" instead of
"Amount") are resolved via a versioned mapping file (field_map.py) and
logged — that's the SCHEMA_DRIFT signal, applied here, detected in
detectors.py.
"""
from __future__ import annotations
import email
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from pypdf import PdfReader

from pipeline.contracts import CanonicalRecord, SourceFormat
from pipeline.field_map import CANONICAL_FIELD_MAP


def _hash_bytes(b: bytes) -> str:
    return "sha256:" + hashlib.sha256(b).hexdigest()


def _apply_field_map(raw: Dict[str, Any]) -> tuple[Dict[str, Any], Dict[str, str]]:
    """Maps known field-name variants onto the canonical schema.
    Returns (mapped_dict, {original_name: canonical_name}) — the latter is
    exactly what SCHEMA_DRIFT logs.
    """
    mapped: Dict[str, Any] = {}
    renamed: Dict[str, str] = {}
    for k, v in raw.items():
        key_norm = k.strip().lower()
        canon_key = CANONICAL_FIELD_MAP.get(key_norm, key_norm)
        if canon_key != key_norm:
            renamed[k] = canon_key
        mapped[canon_key] = v
    return mapped, renamed


def _parse_kv_block(text: str) -> Dict[str, Any]:
    """Parses the simple 'Key: value' block format used by both the .eml
    bodies and the .pdf work-request sheets in this seed."""
    out: Dict[str, Any] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, _, val = line.partition(":")
        out[key.strip()] = val.strip()
    return out


def _parse_feed(path: Path) -> List[Dict[str, Any]]:
    items = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for item in items:
        out.append({"raw": item, "source_path": f"{path.name}#{item.get('id')}",
                    "source_bytes": json.dumps(item, sort_keys=True).encode("utf-8")})
    return out


def _parse_pdf(path: Path) -> Dict[str, Any]:
    reader = PdfReader(str(path))
    text = "\n".join(p.extract_text() or "" for p in reader.pages)
    kv = _parse_kv_block(text)
    return {"raw": kv, "source_path": str(path), "source_bytes": path.read_bytes()}


def _parse_eml(path: Path) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    msg = email.message_from_bytes(raw_bytes)
    body = msg.get_payload(decode=True)
    body_text = body.decode("utf-8", errors="replace") if body else (msg.get_payload() or "")
    kv = _parse_kv_block(body_text)
    return {"raw": kv, "source_path": str(path), "source_bytes": raw_bytes}


def _coerce_amount(v: Any):
    if v is None or v == "" or (isinstance(v, str) and v.strip().lower() in {"null", "none", "tbd"}):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _coerce_version(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 1


def _to_canonical(entry: Dict[str, Any], fmt: SourceFormat) -> CanonicalRecord:
    mapped, renamed = _apply_field_map(entry["raw"])
    rec_id = str(mapped.get("id") or "").strip()
    if not rec_id:
        raise ValueError(f"record at {entry['source_path']} has no id")
    return CanonicalRecord(
        id=rec_id,
        owner=mapped.get("owner"),
        deadline=mapped.get("deadline"),
        category=mapped.get("category"),
        amount=_coerce_amount(mapped.get("amount")),
        notes=mapped.get("notes"),
        version=_coerce_version(mapped.get("version", 1)),
        source_format=fmt,
        source_path=entry["source_path"],
        source_version_hash=_hash_bytes(entry["source_bytes"]),
        raw_field_names=renamed,
    )


def load_all(seed_dir: Path) -> List[CanonicalRecord]:
    """Loads every record from feed.json + inbox/*.{eml,pdf} into canonical
    form. Does NOT resolve versioning here — that's orchestration's job
    (SUPERSEDED_VERSION is a cross-record decision, not a parse-time one).
    """
    records: List[CanonicalRecord] = []

    feed_path = seed_dir / "feed.json"
    if feed_path.exists():
        for entry in _parse_feed(feed_path):
            records.append(_to_canonical(entry, SourceFormat.FEED))

    inbox = seed_dir / "inbox"
    if inbox.exists():
        for p in sorted(inbox.glob("*.pdf")):
            records.append(_to_canonical(_parse_pdf(p), SourceFormat.PDF))
        for p in sorted(inbox.glob("*.eml")):
            records.append(_to_canonical(_parse_eml(p), SourceFormat.EML))

    return records
