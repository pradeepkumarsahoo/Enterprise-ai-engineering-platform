# Author: Pradeep Sahoo
"""Use case 6 · capacity planning.

Forecasts the peak of an upcoming promotion from weekly peaks and the promotions calendar, finds
the first constraint and the headroom of every service, and sizes scaling and rightsizing
proposals, all in code. The capacity planner agent explains the forecast and drafts the reason for
each proposal; the platform team approves, and its own pipeline applies. Depends only on ecc_core.
"""
from ecc_core.llm import ClaudeClient
from ecc_core.plugin import UseCase

from .cli import register
from .drafting import SCHEMA, SYSTEM_PROMPT, MockDrafter, render_request
from .forecast import HEADROOM_MIN, HEADROOM_TARGET, MIN_WEEKS, OVER_CPU_P95_MAX, OVER_HEADROOM_MIN, Limits, forecast
from .sources import CapacityData

__version__ = "0.2.0"


class ClaudeDrafter:
    """Use case 6's prompt and schema on the shared Claude client."""
    name = "claude"

    def __init__(self, client: ClaudeClient):
        self.client = client

    def draft(self, plan) -> dict:
        return self.client.complete_json(SYSTEM_PROMPT, render_request(plan), SCHEMA)


def get_drafter(name: str, client_factory=ClaudeClient):
    if name == "mock":
        return MockDrafter()
    if name == "claude":
        return ClaudeDrafter(client_factory())
    raise ValueError(f"Unknown provider: {name} (use 'mock' or 'claude')")


USE_CASE = UseCase(
    key="capacity",
    title="Capacity planning",
    summary="peak forecast from weekly peaks and the promotions calendar, headroom per service, scaling proposals",
    register=register,
    paths=("capacity_dir",),
    sources=("team_directory",),
    settings={"headroom_min": HEADROOM_MIN, "headroom_target": HEADROOM_TARGET, "over_headroom_min": OVER_HEADROOM_MIN,
              "over_cpu_p95_max": OVER_CPU_P95_MAX, "min_weeks": MIN_WEEKS, "event": ""},
    gates={"band_accuracy_min": 0.9, "first_constraint_match": True, "proposal_sizes_match": True,
           "rejected_drafts_max": 0, "invented_figures_max": 0, "changes_applied_max": 0, "note": ""},
)

__all__ = ["CapacityData", "ClaudeDrafter", "Limits", "MockDrafter", "USE_CASE", "forecast", "get_drafter"]
