"""
The agent roster — single source of truth. Every agent name used anywhere
in the codebase (worker.py, verifier.py, orchestrator.py, probes/*) must
appear here, and every `can_call` edge here must name a real agent, or
verify_audit.py check #10 fails.
"""
from __future__ import annotations
from pipeline.contracts import AgentDef, AgentRole
from pipeline.agents.worker import MODEL_CHEAP, MODEL_STRONG
from pipeline.agents.verifier import MODEL as VERIFIER_MODEL

ORCHESTRATOR = "orch-1"
WORKER_CHEAP = "worker-cheap"
WORKER_STRONG = "worker-strong"
VERIFIER = "verifier-1"

WORKER_NAMES = {WORKER_CHEAP, WORKER_STRONG}
VERIFIER_NAMES = {VERIFIER}


def build_roster() -> list[AgentDef]:
    return [
        AgentDef(
            name=ORCHESTRATOR, role=AgentRole.ORCHESTRATOR,
            models=[], prompt_version="orchestrator-v1",
            can_call=[WORKER_CHEAP, WORKER_STRONG, VERIFIER],
        ),
        AgentDef(
            name=WORKER_CHEAP, role=AgentRole.WORKER,
            models=[MODEL_CHEAP], prompt_version="worker-v1",
            can_call=[],
        ),
        AgentDef(
            name=WORKER_STRONG, role=AgentRole.WORKER,
            models=[MODEL_STRONG], prompt_version="worker-v1",
            can_call=[],
        ),
        AgentDef(
            name=VERIFIER, role=AgentRole.VERIFIER,
            models=[VERIFIER_MODEL], prompt_version="verifier-v1",
            can_call=[WORKER_CHEAP, WORKER_STRONG],  # may bounce back for one retry
        ),
    ]
