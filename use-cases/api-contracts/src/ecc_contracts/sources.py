# Author: Pradeep Sahoo
"""Read-only sources for use case 8.

In production: published contracts from the schema registry and the API spec repository, proposed
schemas from open pull requests, which fields each consumer reads from distributed traces, consumer
contract tests from the CI test registry, and owners and declared consumers from the service
catalogue. Here they come from the synthetic JSON files. There is no write method: a notice goes to
an approval queue, and the migration itself belongs to the producer and consumer teams.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ecc_core.sources import read_data


@dataclass
class ContractData:
    registry: dict         # contract -> kind, format, producer, version, file, fields
    changes: list          # id, contract, from_version, to_version, release, change, pr, title, fields (proposed)
    reads: list            # consumer, contract, version, last_seen, count, fields (from traces)
    tests: list            # id, consumer, contract, fields (consumer contract tests in CI)
    catalogue: dict        # services (owner) and contracts (producer, declared consumers)
    as_of: date

    @classmethod
    def load(cls, contracts_dir: Path, catalogue: Path) -> "ContractData":
        d = Path(contracts_dir)
        reg = read_data(d / "registry.json")
        return cls(reg["contracts"], read_data(d / "proposed_changes.json")["changes"],
                   read_data(d / "traces.json")["reads"], read_data(d / "contract_tests.json")["tests"],
                   read_data(Path(catalogue)), date.fromisoformat(reg["as_of"]))
