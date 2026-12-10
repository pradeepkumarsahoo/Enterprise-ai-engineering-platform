# Author: Pradeep Sahoo
"""Read-only sources for use case 7.

In production: recovery targets (RTO, RPO) and tier from the service catalogue, drill records from
the DR tool or the chaos engineering platform, DR plans from the DR tool, and the platform inventory
with the change that retired each resource. Here they come from the synthetic JSON files. There is no
write method: a drill request goes to an approval queue, and a plan fix goes to the plan's owner.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ecc_core.sources import read_data


@dataclass
class DrData:
    targets: dict          # service -> tier, owner, rto_min, rpo_min, plan (None = no plan)
    drills: list           # id, service, date, environment, scenario, measured_rto_min, measured_rpo_min, failed_steps
    plans: dict            # plan id -> service, updated, scenario, abort_if, steps [{n, text, uses}]
    infrastructure: dict   # resource -> status (active | retired), retired_on, change, replaced_by
    as_of: date

    @classmethod
    def load(cls, dr_dir: Path) -> "DrData":
        d = Path(dr_dir)
        t = read_data(d / "targets.json")
        return cls(t["services"], read_data(d / "drills.json")["drills"], read_data(d / "plans.json")["plans"],
                   read_data(d / "infrastructure.json")["resources"], date.fromisoformat(t["as_of"]))
