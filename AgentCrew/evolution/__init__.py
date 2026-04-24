"""Self-evolution safety primitives for AgentCrew."""
from .domains import (
    EvolutionDomain,
    EvolutionPolicy,
    EvolutionProposal,
    EvolutionTarget,
    ProposalStatus,
    ProposalStore,
    built_in_targets,
    default_policies,
)
from .git_ops import GitWorkspace, GitWorkspaceStatus
from .ledger import EvolutionEvent, EvolutionLedger
from .pipeline import EvolutionPipeline
from .validator import ValidationGate, ValidationResult

__all__ = [
    "EvolutionDomain",
    "EvolutionPolicy",
    "EvolutionProposal",
    "EvolutionTarget",
    "ProposalStatus",
    "ProposalStore",
    "built_in_targets",
    "default_policies",
    "EvolutionEvent",
    "EvolutionLedger",
    "EvolutionPipeline",
    "GitWorkspace",
    "GitWorkspaceStatus",
    "ValidationGate",
    "ValidationResult",
]
