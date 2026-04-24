"""Project-wide exception hierarchy for AgentCrew."""
from __future__ import annotations


class AgentCrewError(Exception):
    """Base class for all public AgentCrew exceptions."""


class AgentCrewConfigError(AgentCrewError):
    """Raised when runtime configuration cannot be loaded or validated."""


class AgentCrewTaskError(AgentCrewError):
    """Raised when task creation, lookup, or execution fails."""


class AgentCrewPersistenceError(AgentCrewError):
    """Raised when state persistence operations fail."""


class AgentCrewCommunicationError(AgentCrewError):
    """Raised when message communication operations fail."""
