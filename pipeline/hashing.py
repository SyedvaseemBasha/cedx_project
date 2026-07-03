"""
Canonical hashing — MUST match verify_audit.py's canon()/sha() byte-for-byte,
since that script recomputes these hashes independently and fails you if they
don't match. Any change here has to be mirrored there (and vice versa, though
you're not allowed to edit verify_audit.py).
"""
from __future__ import annotations
import hashlib
import json


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha(obj) -> str:
    return "sha256:" + hashlib.sha256(canon(obj)).hexdigest()


def sha_bytes(b: bytes) -> str:
    return "sha256:" + hashlib.sha256(b).hexdigest()
