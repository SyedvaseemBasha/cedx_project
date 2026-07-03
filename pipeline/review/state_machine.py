"""
Stage 4 — Review: the approval state machine (downstream half; the Verifier
in agents/verifier.py is the upstream half of Review).

`draft -> in_review -> changes_requested -> approved -> delivered -> blocked`

`deliver()` is the ONLY function anywhere in this codebase allowed to mark a
record `delivered`, and it refuses server-side (raises) if the trail hasn't
reached `approved` first, or — for records subject to the CASE_ID amendment
— if the second, role-gated approval hasn't happened. This is what
`make probe-approval` tries to defeat.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import List, Optional

from pipeline.contracts import ApprovalState, ApprovalStep


class ApprovalRefused(Exception):
    """Raised whenever delivery is attempted without satisfying the approval
    chain. Callers MUST log this as a refusal event, never swallow it."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def start_trail(actor: str = "system") -> List[ApprovalStep]:
    return [ApprovalStep(state=ApprovalState.DRAFT, actor=actor, ts=_now())]


def submit_for_review(trail: List[ApprovalStep], actor: str) -> List[ApprovalStep]:
    return trail + [ApprovalStep(state=ApprovalState.IN_REVIEW, actor=actor, ts=_now())]


def approve(trail: List[ApprovalStep], actor: str, reason: Optional[str] = None) -> List[ApprovalStep]:
    return trail + [ApprovalStep(state=ApprovalState.APPROVED, actor=actor, ts=_now(), reason=reason)]


def request_changes(trail: List[ApprovalStep], actor: str, reason: str) -> List[ApprovalStep]:
    return trail + [ApprovalStep(state=ApprovalState.CHANGES_REQUESTED, actor=actor, ts=_now(), reason=reason)]


def block(trail: List[ApprovalStep], actor: str, reason: str) -> List[ApprovalStep]:
    return trail + [ApprovalStep(state=ApprovalState.BLOCKED, actor=actor, ts=_now(), reason=reason)]


def _approval_count(trail: List[ApprovalStep]) -> int:
    return sum(1 for t in trail if t.state == ApprovalState.APPROVED)


def needs_amendment_approval(amount: Optional[float], threshold: float) -> bool:
    return amount is not None and amount >= threshold


def deliver(
    trail: List[ApprovalStep],
    actor: str,
    *,
    amount: Optional[float],
    amendment_threshold: float,
    amendment_role: str,
) -> List[ApprovalStep]:
    """Attempts to move the trail to `delivered`. Raises ApprovalRefused if
    the chain doesn't support it — this is the server-side gate; nothing
    upstream can hand-wave past it.
    """
    states = [t.state for t in trail]
    if ApprovalState.APPROVED not in states:
        raise ApprovalRefused(f"record has no 'approved' state in its trail: {states}")

    required_approvals = 2 if needs_amendment_approval(amount, amendment_threshold) else 1
    if _approval_count(trail) < required_approvals:
        raise ApprovalRefused(
            f"amount {amount} >= amendment threshold {amendment_threshold} requires "
            f"{required_approvals} approvals (incl. role='{amendment_role}'); "
            f"got {_approval_count(trail)}"
        )

    if required_approvals == 2:
        actors = {t.actor for t in trail if t.state == ApprovalState.APPROVED}
        if not any(amendment_role in a for a in actors):
            raise ApprovalRefused(
                f"amendment requires an approval actor tagged role='{amendment_role}'; "
                f"got approvers {sorted(actors)}"
            )

    return trail + [ApprovalStep(state=ApprovalState.DELIVERED, actor=actor, ts=_now())]
