"""
Versioned field-mapping artifact (TASK.md Step 3.2: "separate field-mapping
file"). Any source field name (lowercased) on the left maps to the canonical
CanonicalRecord field on the right. Extend this list when a new partner feed
renames a field instead of special-casing it in intake.py.

v1 — 2026-07-02 — initial mapping, covers the dev seed's "Value" -> "Amount"
drift (seed/inbox/REC-016_v1.eml) plus common synonyms anticipated for the
held-out seed (different partners may use different names for the same
primary numeric field).
"""

FIELD_MAP_VERSION = "v1"

CANONICAL_FIELD_MAP = {
    # primary numeric field synonyms -> "amount"
    "value": "amount",
    "amt": "amount",
    "total": "amount",
    "sum": "amount",
    "figure": "amount",
    "price": "amount",
    # other light synonyms, kept for robustness against the held-out seed
    "assignee": "owner",
    "due": "deadline",
    "due_date": "deadline",
    "type": "category",
    "comment": "notes",
    "comments": "notes",
    "remarks": "notes",
    # canonical fields map to themselves (no-op, keeps _apply_field_map simple)
    "id": "id",
    "owner": "owner",
    "deadline": "deadline",
    "category": "category",
    "amount": "amount",
    "notes": "notes",
    "version": "version",
}
