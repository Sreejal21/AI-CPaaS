"""Multi-agent routing: decide whether the generic agent or a specialist should own the call."""
from __future__ import annotations

from src.agents.profile import Profile


def pick_agent(p: Profile, current: str, luxury_budget_cr: float = 5.0) -> str:
    """Returns 'generic' or 'luxury'. Once escalated to luxury we stay there (no ping-pong)."""
    if current == "luxury":
        return "luxury"
    if p.wants_luxury or p.ptype == "penthouse":
        return "luxury"
    if p.budget_cr and p.budget_cr >= luxury_budget_cr:
        return "luxury"
    return "generic"
