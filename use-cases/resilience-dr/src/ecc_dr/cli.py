# Author: Pradeep Sahoo
"""Commands for use case 7, registered under `ecc dr`.

    ecc dr check | evaluate | decide <DRILL-ID> --by NAME [--reject] [--note TEXT] | status

Data locations, thresholds and pilot gates come from [use_cases.dr] in the product configuration;
the team directory (who may approve a drill) comes from [sources].
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ecc_core.plugin import Context
from ecc_core.sources import read_data

PROVIDERS = ["mock", "claude"]


def register(p: argparse.ArgumentParser, ctx: Context) -> None:
    p.add_argument("--workdir", help="default: <runs>/dr")
    sub = p.add_subparsers(dest="dr_cmd", required=True)

    def workdir(a) -> Path:
        return Path(a.workdir) if a.workdir else ctx.runs

    def limits():
        from .readiness import Limits
        return Limits(**ctx.settings)

    def data():
        from .sources import DrData
        return DrData.load(ctx.path("dr_dir"))

    def drafter(a):
        from . import get_drafter
        return get_drafter(ctx.provider_name(a.provider), ctx.claude)

    def cmd_check(a) -> int:
        from .review import run
        r = run(data(), drafter(a), workdir(a), limits())
        k = r["kpis"]
        print(f"{r['review_id']}: {k['drilled_recently']} of {k['in_scope']} services drilled in the review window "
              f"({k['untested']} never, {k['stale']} stale); {k['met_rto']} of {k['drilled_recently']} met the RTO "
              f"target; {k['broken_plans']} plan(s) with broken steps; {len(r['drills'])} drill request(s), "
              f"{len(r['rejected_drafts'])} draft(s) rejected by validation.")
        print(f"Report: {workdir(a) / 'report.html'}  (no drill was run; requests wait for the owning team)")
        return 0

    def cmd_evaluate(a) -> int:
        from .review import evaluate, run
        out = workdir(a)
        r = run(data(), drafter(a), out, limits())
        ev = evaluate(r, read_data(ctx.path("dr_dir") / "labels.json"), ctx.gates)
        (out / "evaluation.md").write_text(ev["report_md"], encoding="utf-8")
        print(ev["report_md"])
        return 0 if ev["passed"] else 1

    def cmd_decide(a) -> int:
        from .review import decide
        entry = decide(workdir(a), a.drill, a.by, not a.reject, read_data(ctx.source("team_directory")), a.note or "")
        print(json.dumps(entry, indent=2))
        return 0

    def cmd_status(a) -> int:
        from .review import status
        print(json.dumps(status(workdir(a)), indent=2, ensure_ascii=False))
        return 0

    c = sub.add_parser("check", help="Check DR readiness, plan steps and propose sandbox drills")
    c.add_argument("--provider", choices=PROVIDERS)
    c.set_defaults(fn=cmd_check)
    e = sub.add_parser("evaluate", help="Check, then score against labels and pilot gates")
    e.add_argument("--provider", choices=PROVIDERS)
    e.set_defaults(fn=cmd_evaluate)
    d = sub.add_parser("decide", help="The owning team approves or rejects a drill request")
    d.add_argument("drill")
    d.add_argument("--by", required=True)
    d.add_argument("--reject", action="store_true")
    d.add_argument("--note")
    d.set_defaults(fn=cmd_decide)
    s = sub.add_parser("status", help="Drill requests and decisions for the latest review")
    s.set_defaults(fn=cmd_status)
