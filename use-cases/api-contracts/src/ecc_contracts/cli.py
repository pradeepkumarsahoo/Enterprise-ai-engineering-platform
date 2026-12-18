# Author: Pradeep Sahoo
"""Commands for use case 8, registered under `ecc contracts`.

    ecc contracts check | evaluate | decide <NOTICE-ID> --by NAME [--reject] [--note TEXT] | status

Data locations, rule settings and pilot gates come from [use_cases.contracts] in the product
configuration; the service catalogue (owners, declared consumers) and the team directory (who may
approve a notice) come from [sources].
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ecc_core.plugin import Context
from ecc_core.sources import read_data

PROVIDERS = ["mock", "claude"]


def register(p: argparse.ArgumentParser, ctx: Context) -> None:
    p.add_argument("--workdir", help="default: <runs>/contracts")
    sub = p.add_subparsers(dest="contracts_cmd", required=True)

    def workdir(a) -> Path:
        return Path(a.workdir) if a.workdir else ctx.runs

    def limits():
        from .checks import Limits
        return Limits(**ctx.settings)

    def data():
        from .sources import ContractData
        return ContractData.load(ctx.path("contracts_dir"), ctx.source("catalogue"))

    def drafter(a):
        from . import get_drafter
        return get_drafter(ctx.provider_name(a.provider), ctx.claude)

    def cmd_check(a) -> int:
        from .review import run
        r = run(data(), drafter(a), workdir(a), limits())
        k = r["kpis"]
        print(f"{r['check_id']}: {k['breaking']} of {k['changes']} proposed contract changes breaking; "
              f"{k['affected']} of {k['consumers']} consumers affected ({k['breaks_silently']} silently, "
              f"{k['unknown_usage']} unknown usage); {k['undeclared']} undeclared consumer(s); {len(r['notices'])} "
              f"notice(s), {len(r['rejected_drafts'])} draft(s) rejected by validation.")
        print(f"Report: {workdir(a) / 'report.html'}  (nothing was sent; notices wait for the producer team)")
        return 0

    def cmd_evaluate(a) -> int:
        from .review import evaluate, run
        out = workdir(a)
        r = run(data(), drafter(a), out, limits())
        ev = evaluate(r, read_data(ctx.path("contracts_dir") / "labels.json"), ctx.gates)
        (out / "evaluation.md").write_text(ev["report_md"], encoding="utf-8")
        print(ev["report_md"])
        return 0 if ev["passed"] else 1

    def cmd_decide(a) -> int:
        from .review import decide
        entry = decide(workdir(a), a.notice, a.by, not a.reject, read_data(ctx.source("team_directory")), a.note or "")
        print(json.dumps(entry, indent=2))
        return 0

    def cmd_status(a) -> int:
        from .review import status
        print(json.dumps(status(workdir(a)), indent=2, ensure_ascii=False))
        return 0

    c = sub.add_parser("check", help="Check proposed contract changes, consumers, migration plan and notices")
    c.add_argument("--provider", choices=PROVIDERS)
    c.set_defaults(fn=cmd_check)
    e = sub.add_parser("evaluate", help="Check, then score against labels and pilot gates")
    e.add_argument("--provider", choices=PROVIDERS)
    e.set_defaults(fn=cmd_evaluate)
    d = sub.add_parser("decide", help="The producer team approves or rejects sending a notice")
    d.add_argument("notice")
    d.add_argument("--by", required=True)
    d.add_argument("--reject", action="store_true")
    d.add_argument("--note")
    d.set_defaults(fn=cmd_decide)
    s = sub.add_parser("status", help="Notices and decisions for the latest check")
    s.set_defaults(fn=cmd_status)
