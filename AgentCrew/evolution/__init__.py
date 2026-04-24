"""Self-evolution safety primitives for AgentCrew."""
from .assets import (
    MemoryPolicyProfile,
    MemoryPolicyRegistry,
    PromptRegistry,
    PromptTemplate,
    RoleProfile,
    RoleRegistry,
)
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
from .prompting import PromptAssembler
from .recommendations import EvolutionRecommendation, EvolutionRecommender
from .reporting import EvolutionReport, EvolutionReportStore
from .scoring import EvolutionScore, EvolutionScorer
from .validator import ValidationGate, ValidationResult

__all__ = [
    "EvolutionRecommendation",
    "EvolutionRecommender",
    "EvolutionScore",
    "EvolutionScorer",
    "EvolutionReport",
    "EvolutionReportStore",
    "PromptAssembler",
    "MemoryPolicyProfile",
    "MemoryPolicyRegistry",
    "PromptRegistry",
    "PromptTemplate",
    "RoleProfile",
    "RoleRegistry",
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
