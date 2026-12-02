# Author: Pradeep Sahoo
"""Commands for use case 6, registered under `ecc capacity`.

    ecc capacity forecast | evaluate | decide <PROP-ID> --by NAME [--reject] [--note TEXT] | status

Data locations, thresholds and pilot gates come from [use_cases.capacity] in the product
configuration; the team directory (who may approve) comes from [sources].
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ecc_core.plugin import Context
from ecc_core.sources import read_data

PROVIDERS = ["mock", "claude"]


def register(p: argparse.ArgumentParser, ctx: Context) -> None:
    p.add_argument("--workdir", help="default: <runs>/capacity")
    sub = p.add_subparsers(dest="capacity_cmd", required=True)

    def workdir(a) -> Path:
        return Path(a.workdir) if a.workdir else ctx.runs

    def limits():
        from .forecast import Limits
        return Limits(**ctx.settings)

    def data():
        from .sources import CapacityData
        return CapacityData.load(ctx.path("capacity_dir"))

    def drafter(a):
        from . import get_drafter
        return get_drafter(ctx.provider_name(a.provider), ctx.claude)

    def cmd_forecast(a) -> int:
        from .review import run
        r = run(data(), drafter(a), workdir(a), limits())
        k = r["kpis"]
        print(f"{r['event']['id']} ({r['event']['start']}): first constraint {r['first_constraint']}, "
              f"{k['short_or_tight']} of {k['services']} services short or tight, {k['over_provisioned']} over-provisioned, "
              f"{k['unknown']} without a forecast; {len(r['proposals'])} proposal(s), "
              f"{len(r['rejected_drafts'])} draft(s) rejected by validation.")
        print(f"Report: {workdir(a) / 'report.html'}  (nothing was scaled; proposals wait for the platform team)")
        return 0

    def cmd_evaluate(a) -> int:
        from .review import evaluate, run
        out = workdir(a)
        r = run(data(), drafter(a), out, limits())
        labels = read_data(ctx.path("capacity_dir") / "labels.json")
        ev = evaluate(r, labels, ctx.gates)
        (out / "evaluation.md").write_text(ev["report_md"], encoding="utf-8")
        print(ev["report_md"])
        return 0 if ev["passed"] else 1

    def cmd_decide(a) -> int:
        from .review import decide
        entry = decide(workdir(a), a.proposal, a.by, not a.reject, read_data(ctx.source("team_directory")), a.note or "")
        print(json.dumps(entry, indent=2))
        return 0

    def cmd_status(a) -> int:
        from .review import status
        print(json.dumps(status(workdir(a)), indent=2, ensure_ascii=False))
        return 0

    f = sub.add_parser("forecast", help="Forecast the next promotion peak, headroom and proposals")
    f.add_argument("--provider", choices=PROVIDERS)
    f.set_defaults(fn=cmd_forecast)
    e = sub.add_parser("evaluate", help="Forecast, then score against labels and pilot gates")
    e.add_argument("--provider", choices=PROVIDERS)
    e.set_defaults(fn=cmd_evaluate)
    d = sub.add_parser("decide", help="The platform team approves or rejects a scaling proposal")
    d.add_argument("proposal")
    d.add_argument("--by", required=True)
    d.add_argument("--reject", action="store_true")
    d.add_argument("--note")
    d.set_defaults(fn=cmd_decide)
    s = sub.add_parser("status", help="Proposals and decisions for the latest forecast")
    s.set_defaults(fn=cmd_status)
