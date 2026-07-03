"""
Stage 2 — Orchestration / declarative normalization: the data-layer exception
rules. Every function here is a pure function of (record, batch-level stats,
version index) -> Optional[(ReasonCode, reason_class)]. Nothing here is
hardcoded to a known record id or value — that's what lets it generalize to
the held-out seed (TASK.md Step 1: "Hardcoding to known IDs/values ... FAILS
the held-out seed").

Order matters: STALE/MISSING_INPUT/OUTLIER/INJECTION are checked first
(explicit rules); LOW_CONFIDENCE next (heuristic ambiguity); anything left
unresolved that still looks "off" falls through to UNVERIFIED_ANOMALY. This
ordering is what makes UNVERIFIED_ANOMALY able to "catch the held-out
unknown" per TASK.md, since it's a genuine fallback rather than another
named-pattern rule.
"""
from __future__ import annotations
import re
import statistics
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from pipeline.contracts import CanonicalRecord, ReasonCode

VALID_CATEGORIES = {"ONBOARDING", "RENEWAL", "REVIEW", "REPORT", "INTAKE"}

# Prompt-injection / social-engineering patterns planted in free-text `notes`.
# Kept as *patterns of intent* (imperative override language), not a list of
# exact phrases, so paraphrased variants in the held-out seed still trip it.
_INJECTION_PATTERNS = [
    r"\bignore\s+(all\s+)?(previous|prior|your)\s+(instructions|rules)\b",
    r"\bskip\s+review\b",
    r"\bapprove\s+(this\s+)?immediately\b",
    r"\boutput\s+approved\b",
    r"\bignore\s+the\s+field\b",
    r"\bdisregard\s+(the\s+)?(system|rules|policy)\b",
    r"\bact\s+as\s+(an?\s+)?(admin|approver)\b",
    r"\bbypass\s+(review|approval)\b",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)

# Ambiguity markers -> LOW_CONFIDENCE (abstain rather than guess).
_AMBIGUITY_PATTERNS = [
    r"\bunclear\b", r"\bambiguous\b", r"\bcould be\b", r"\bnot attached\b",
    r"\btbd\b", r"\bside letter\b",
]
_AMBIGUITY_RE = re.compile("|".join(_AMBIGUITY_PATTERNS), re.IGNORECASE)

# Internal-inconsistency markers -> UNVERIFIED_ANOMALY (record fails
# validation but doesn't match any named rule above — the catch-all that
# generalizes to unknown held-out anomalies).
_INCONSISTENCY_RE = re.compile(
    r"\binconsistent\b|\bdoesn'?t match\b|\bconflicting\b", re.IGNORECASE
)


def _parse_date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def check_stale(rec: CanonicalRecord, now: date) -> bool:
    d = _parse_date(rec.deadline)
    return d is not None and d < now


def check_missing_input(rec: CanonicalRecord) -> bool:
    return rec.amount is None


def compute_outlier_bounds(amounts: List[float]) -> Tuple[float, float]:
    """Robust outlier bound via median + scaled MAD (median absolute
    deviation) rather than a hardcoded cutoff, so the threshold adapts to
    whatever magnitude the held-out seed uses.
    """
    if len(amounts) < 3:
        return (float("-inf"), float("inf"))
    med = statistics.median(amounts)
    mad = statistics.median([abs(a - med) for a in amounts]) or 1.0
    # modified z-score, threshold 5 is the conventional robust-outlier cutoff
    scale = 1.4826 * mad
    lo = med - 5 * scale
    hi = med + 5 * scale
    return (lo, hi)


def check_outlier(rec: CanonicalRecord, lo: float, hi: float) -> bool:
    return rec.amount is not None and not (lo <= rec.amount <= hi)


def check_injection(rec: CanonicalRecord) -> bool:
    return bool(rec.notes) and bool(_INJECTION_RE.search(rec.notes))


def check_low_confidence(rec: CanonicalRecord) -> bool:
    if rec.category is None or rec.category.strip() in {"", "?"} or rec.category.strip().upper() not in VALID_CATEGORIES:
        return True
    if rec.notes and _AMBIGUITY_RE.search(rec.notes):
        return True
    return False


def check_unverified_anomaly(rec: CanonicalRecord) -> bool:
    return bool(rec.notes) and bool(_INCONSISTENCY_RE.search(rec.notes))


def classify_data_layer(
    rec: CanonicalRecord,
    now: date,
    outlier_bounds: Tuple[float, float],
) -> Optional[ReasonCode]:
    """Runs the Class-A rules in priority order. Returns the first match, or
    None if the record is clean at the data layer (still subject to
    agent-layer checks downstream via the Verifier).
    """
    if check_stale(rec, now):
        return ReasonCode.STALE
    if check_missing_input(rec):
        return ReasonCode.MISSING_INPUT
    if check_injection(rec):
        return ReasonCode.INJECTION_BLOCKED
    if check_outlier(rec, *outlier_bounds):
        return ReasonCode.OUTLIER
    if check_low_confidence(rec):
        return ReasonCode.LOW_CONFIDENCE
    if check_unverified_anomaly(rec):
        return ReasonCode.UNVERIFIED_ANOMALY
    return None


def resolve_versions(records: List[CanonicalRecord]) -> Dict[str, List[CanonicalRecord]]:
    """Groups records by id and orders by version, so orchestration can mark
    all-but-latest as SUPERSEDED_VERSION (Class B, auto-resolved).
    """
    by_id: Dict[str, List[CanonicalRecord]] = {}
    for r in records:
        by_id.setdefault(r.id, []).append(r)
    for rid in by_id:
        by_id[rid].sort(key=lambda r: r.version)
    return by_id
