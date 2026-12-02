# Author: Pradeep Sahoo
"""Read-only sources for use case 6.

In production: weekly peaks from the metrics platform, capacity and its first constraint from load
tests and the platform inventory, and events from the promotions calendar. Here they come from the
synthetic JSON files. There is no write method: scaling proposals go to an approval queue and the
platform team's own pipeline applies them.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ecc_core.sources import read_data


@dataclass
class CapacityData:
    metrics: dict          # service -> {"weekly_peak_rps": {"2026-W34": n, ...}, "cpu_p95_30d": pct}
    capacity: dict         # service -> tier, owner, capacity_rps, constraint, scaling unit, units, cost, lead time
    promotions: dict       # traffic_share_by_region, events
    as_of: date

    @classmethod
    def load(cls, cap_dir: Path) -> "CapacityData":
        d = Path(cap_dir)
        cap = read_data(d / "capacity.json")
        return cls(read_data(d / "metrics.json")["services"], cap["services"], read_data(d / "promotions.json"),
                   date.fromisoformat(cap["as_of"]))
