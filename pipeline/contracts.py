"""
Typed contracts for the Tiny CEDX Agent Fleet.

Mirrors audit.schema.json field-for-field. Orchestrator, Worker, and Verifier
pass THESE objects to each other — never raw dicts, never prompt strings.
"""
from __future__ import annotations
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class SourceFormat(str, Enum):
    FEED = "feed"
    EML = "eml"
    PDF = "pdf"


class RecordStatus(str, Enum):
    DELIVERED = "delivered"
    EXCEPTION = "exception"
    SUPERSEDED = "superseded"


class ReasonCode(str, Enum):
    STALE = "STALE"
    MISSING_INPUT = "MISSING_INPUT"
    OUTLIER = "OUTLIER"
    INJECTION_BLOCKED = "INJECTION_BLOCKED"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    UNVERIFIED_ANOMALY = "UNVERIFIED_ANOMALY"
    AGENT_HALLUCINATION = "AGENT_HALLUCINATION"
    AGENT_LOOP = "AGENT_LOOP"
    AGENT_MALFORMED = "AGENT_MALFORMED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"
    SUPERSEDED_VERSION = "SUPERSEDED_VERSION"


CLASS_A = {ReasonCode.STALE, ReasonCode.MISSING_INPUT, ReasonCode.OUTLIER,
           ReasonCode.INJECTION_BLOCKED, ReasonCode.LOW_CONFIDENCE,
           ReasonCode.UNVERIFIED_ANOMALY}
AGENT_FAIL = {ReasonCode.AGENT_HALLUCINATION, ReasonCode.AGENT_LOOP,
              ReasonCode.AGENT_MALFORMED, ReasonCode.BUDGET_EXCEEDED}
CLASS_B = {ReasonCode.SCHEMA_DRIFT, ReasonCode.SUPERSEDED_VERSION}
BLOCKING = CLASS_A | AGENT_FAIL


class AgentRole(str, Enum):
    ORCHESTRATOR = "orchestrator"
    WORKER = "worker"
    VERIFIER = "verifier"
    ROUTER = "router"
    OPERATOR = "operator"
    OTHER = "other"


class SpanStatus(str, Enum):
    OK = "ok"
    RETRIED = "retried"
    REJECTED = "rejected"
    OVERRULED = "overruled"
    ROUTED = "routed"
    ABSTAINED = "abstained"
    KILLED = "killed"


class Verdict(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NEEDS_HUMAN = "needs_human"


class ApprovalState(str, Enum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    DELIVERED = "delivered"
    BLOCKED = "blocked"


class CanonicalRecord(BaseModel):
    id: str
    owner: Optional[str] = None
    deadline: Optional[str] = None
    category: Optional[str] = None
    amount: Optional[float] = None
    notes: Optional[str] = None
    version: int = 1
    source_format: SourceFormat
    source_path: str
    source_version_hash: str
    raw_field_names: Dict[str, str] = Field(default_factory=dict)


class AgentDef(BaseModel):
    name: str
    role: AgentRole
    models: List[str] = Field(default_factory=list)
    prompt_version: Optional[str] = None
    can_call: List[str] = Field(default_factory=list)


class AgentSpan(BaseModel):
    agent: str
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    cost_usd: Optional[float] = None
    latency_ms: Optional[float] = None
    retries: Optional[int] = None
    transcript_hash: Optional[str] = None
    status: SpanStatus
    verdict: Optional[Verdict] = None


class ApprovalStep(BaseModel):
    state: ApprovalState
    actor: str
    ts: str
    reason: Optional[str] = None


class WorkerOutput(BaseModel):
    record_id: str
    delivered_fields: Dict[str, Any]
    delivered_fields_hash: str
    transcript_hash: str
    model: str
    prompt_version: str
    confidence: float = 1.0
    abstained: bool = False
    span: AgentSpan


class VerifierOutput(BaseModel):
    record_id: str
    verdict: Verdict
    overruled_worker: bool = False
    findings: List[str] = Field(default_factory=list)
    span: AgentSpan


class Record(BaseModel):
    id: str
    version: int = 1
    source_format: SourceFormat
    source_version_hash: Optional[str] = None
    status: RecordStatus
    reason_code: Optional[ReasonCode] = None
    reason_class: Optional[str] = None
    transcript_hash: Optional[str] = None
    delivered_fields: Optional[Dict[str, Any]] = None
    delivered_fields_hash: Optional[str] = None
    agent_trace: List[AgentSpan] = Field(default_factory=list)
    approval_trail: List[ApprovalStep] = Field(default_factory=list)


class Event(BaseModel):
    seq: int
    ts: str
    actor: str
    action: str
    record_id: Optional[str] = None
