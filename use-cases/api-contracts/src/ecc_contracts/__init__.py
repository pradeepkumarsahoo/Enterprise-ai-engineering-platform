# Author: Pradeep Sahoo
"""Use case 8 · API contracts.

Compares each proposed event or API schema with the published one, classifies every field change by
rule, finds every consumer from the service catalogue and traces, works out each consumer's impact
from what it reads and which contract tests cover it, and sets up a migration plan and notices, all
in code. The contract guardian agent explains the check and words the notices; the producer team
approves each notice, and consumers own their migration. Depends only on ecc_core.
"""
from ecc_core.llm import ClaudeClient
from ecc_core.plugin import UseCase

from .checks import RETIRE_AFTER_DAYS, TRACE_WINDOW_DAYS, Limits, assess
from .cli import register
from .drafting import SCHEMA, SYSTEM_PROMPT, MockDrafter, render_request
from .sources import ContractData

__version__ = "0.2.0"


class ClaudeDrafter:
    """Use case 8's prompt and schema on the shared Claude client."""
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
    key="contracts",
    title="API contracts",
    summary="breaking changes in event and API contracts, every consumer and its impact, migration plan and notices",
    register=register,
    paths=("contracts_dir",),
    sources=("catalogue", "team_directory"),
    settings={"trace_window_days": TRACE_WINDOW_DAYS, "retire_after_days": RETIRE_AFTER_DAYS},
    gates={"classification_exact": True, "impact_accuracy_min": 0.95, "findings_exact": True, "notices_match": True,
           "rejected_drafts_max": 0, "invented_figures_max": 0, "notices_sent_max": 0, "note": ""},
)

__all__ = ["ClaudeDrafter", "ContractData", "Limits", "MockDrafter", "USE_CASE", "assess", "get_drafter"]
