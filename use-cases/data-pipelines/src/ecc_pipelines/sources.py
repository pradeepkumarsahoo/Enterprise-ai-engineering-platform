# Author: Pradeep Sahoo
"""Read-only sources for use case 9.

In production: the pipeline catalogue (owners, schedules, quality checks, lineage, credentials and the
reports each pipeline feeds) from the data catalogue or orchestrator, run records and row-count history
from the orchestrator and the warehouse's information schema, and change records from the change
system. Here they come from the synthetic JSON files. There is no write method: a notice and a rerun
go to an approval queue, and the orchestrator runs an approved rerun.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ecc_core.sources import read_data


def ts(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@dataclass
class PipelineData:
    pipelines: dict        # name -> owner, kind, schedule, upstream, credential, region?, feeds, checks
    sources: dict          # source system -> kind, owner, region_share?
    reports: dict          # report id -> name, owner, due
    runs: dict             # pipeline -> today's runs, oldest first
    history: dict          # pipeline -> daily row counts
    changes: list          # id, at, type, target, touches?, summary
    as_of: datetime

    @classmethod
    def load(cls, pipelines_dir: Path) -> "PipelineData":
        d = Path(pipelines_dir)
        cat = read_data(d / "catalogue.json")
        runs = read_data(d / "runs.json")
        return cls(cat["pipelines"], cat["sources"], cat["reports"], runs["runs"], runs["history"],
                   read_data(d / "changes.json")["changes"], ts(cat["as_of"]))
