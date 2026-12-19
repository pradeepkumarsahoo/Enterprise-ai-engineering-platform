# Author: Pradeep Sahoo
"""Use case 9 · data pipelines.

Runs freshness, volume, completeness, null-rate and schema checks on every pipeline in the catalogue,
traces each failure upstream through lineage and change records to a likely cause with a points-based
confidence, and proposes reruns in lineage order and notices to the owners of affected reports, all in
code. The data quality tracer agent explains the check and words the notices; the Data platform team
approves notices and each pipeline's owning team approves its rerun. Depends only on ecc_core.
"""
from ecc_core.llm import ClaudeClient
from ecc_core.plugin import UseCase

from .cli import register
from .drafting import SCHEMA, SYSTEM_PROMPT, MockDrafter, render_request
from .quality import CHANGE_LOOKBACK_HOURS, LEAD_CONFIDENCE_MIN, VOLUME_CHANGE_MAX_PCT, Limits, assess
from .sources import PipelineData

__version__ = "0.2.0"


class ClaudeDrafter:
    """Use case 9's prompt and schema on the shared Claude client."""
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
    key="pipelines",
    title="Data pipelines",
    summary="freshness, volume and quality checks, failures traced upstream through lineage, reruns and notices",
    register=register,
    paths=("pipelines_dir",),
    sources=("team_directory",),
    settings={"volume_change_max_pct": VOLUME_CHANGE_MAX_PCT, "change_lookback_hours": CHANGE_LOOKBACK_HOURS,
              "lead_confidence_min": LEAD_CONFIDENCE_MIN},
    gates={"status_accuracy_min": 0.95, "failing_checks_exact": True, "causes_match": True, "reports_match": True,
           "reruns_match": True, "rejected_drafts_max": 0, "invented_figures_max": 0, "actions_taken_max": 0, "note": ""},
)

__all__ = ["ClaudeDrafter", "MockDrafter", "PipelineData", "USE_CASE", "Limits", "assess", "get_drafter"]
