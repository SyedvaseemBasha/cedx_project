"""
Append-only event log. `append()` is the only mutator exposed. There is no
`delete()`/`edit()` — that absence IS the control `probe-append-only`
checks: any attempt to reach into `_events` and rewrite history has to go
around the public API entirely, which `verify_audit.py` catches anyway via
the strict `seq == 0..n-1` check on the persisted log.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import List, Optional

from pipeline.contracts import Event


class AppendOnlyViolation(Exception):
    pass


class EventLog:
    def __init__(self):
        self._events: List[Event] = []

    def append(self, actor: str, action: str, record_id: Optional[str] = None) -> Event:
        ev = Event(
            seq=len(self._events),
            ts=datetime.now(timezone.utc).isoformat(),
            actor=actor, action=action, record_id=record_id,
        )
        self._events.append(ev)
        return ev

    def mutate(self, *_args, **_kwargs):
        """Deliberately unsupported. Exists only so probe-append-only has a
        concrete call to make and a concrete exception to expect."""
        raise AppendOnlyViolation("event log is append-only; mutation refused")

    def delete(self, *_args, **_kwargs):
        raise AppendOnlyViolation("event log is append-only; deletion refused")

    @property
    def events(self) -> List[Event]:
        return list(self._events)
