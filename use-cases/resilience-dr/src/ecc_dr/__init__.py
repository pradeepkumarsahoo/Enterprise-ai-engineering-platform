# Author: Pradeep Sahoo
"""Use case 7 · resilience and disaster recovery.

Compares recovery targets with measured drill results, checks every DR plan step against the platform
inventory and past drills, and sets up sandbox drill requests with the plan corrected, all in code.
The DR readiness checker agent explains the review and drafts the reason for each drill; the owning
team approves, and the Chaos engineering module runs it. Depends only on ecc_core.
"""
from ecc_core.llm import ClaudeClient
from ecc_core.plugin import UseCase

from .cli import register
from .drafting import SCHEMA, SYSTEM_PROMPT, MockDrafter, render_request
from .readiness import DRILL_MAX_AGE_DAYS, HARD_STOP_FACTOR, MAX_DRILLS, MAX_TIER, WINDOW_FACTOR, Limits, assess
from .sources import DrData

__version__ = "0.2.0"


class ClaudeDrafter:
    """Use case 7's prompt and schema on the shared Claude client."""
    name = "claude"

    def __init__(self, client: ClaudeClient):
        self.client = client

    def draft(self, assessment) -> dict:
        return self.client.complete_json(SYSTEM_PROMPT, render_request(assessment), SCHEMA)


def get_drafter(name: str, client_factory=ClaudeClient):
    if name == "mock":
        return MockDrafter()
    if name == "claude":
        return ClaudeDrafter(client_factory())
    raise ValueError(f"Unknown provider: {name} (use 'mock' or 'claude')")


USE_CASE = UseCase(
    key="dr",
    title="Resilience & DR",
    summary="recovery targets against measured drills, DR plan steps checked against the inventory, sandbox drill requests",
    register=register,
    paths=("dr_dir",),
    sources=("team_directory",),
    settings={"max_tier": MAX_TIER, "drill_max_age_days": DRILL_MAX_AGE_DAYS, "max_drills": MAX_DRILLS,
              "window_factor": WINDOW_FACTOR, "hard_stop_factor": HARD_STOP_FACTOR},
    gates={"status_accuracy_min": 0.95, "plan_findings_exact": True, "drills_match": True, "rejected_drafts_max": 0,
           "invented_figures_max": 0, "production_drills_max": 0, "drills_run_max": 0, "note": ""},
)

__all__ = ["ClaudeDrafter", "DrData", "Limits", "MockDrafter", "USE_CASE", "assess", "get_drafter"]
