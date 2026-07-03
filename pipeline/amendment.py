"""
CASE_ID-bound amendment (TASK.md Step 8). Deterministic function of
CASE_ID alone — recomputing it must always give the same (role, threshold)
so a leaked answer for one CASE_ID is useless for another.
"""
from __future__ import annotations
import hashlib

ROLES = ["risk_officer", "legal_counsel", "compliance", "finance_controller"]


def compute_amendment(case_id: str) -> tuple[str, float]:
    h = hashlib.sha256(case_id.encode("utf-8")).hexdigest()
    role = ROLES[int(h[0], 16) % 4]
    threshold = 10000 + (int(h[1:3], 16) % 50) * 1000
    return role, float(threshold)
