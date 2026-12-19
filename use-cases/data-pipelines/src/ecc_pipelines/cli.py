# Author: Pradeep Sahoo
"""Commands for use case 9, registered under `ecc pipelines`.

    ecc pipelines check | evaluate | decide <NOTICE-ID | RERUN-ID> --by NAME [--reject] [--note TEXT] | status

Data locations, thresholds and pilot gates come from [use_cases.pipelines] in the product
configuration; the team directory (who may approve a notice or a rerun) comes from [sources].
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ecc_core.plugin import Context
from ecc_core.sources import read_data

PROVIDERS = ["mock", "claude"]


def register(p: argparse.ArgumentParser, ctx: Context) -> None:
    p.add_argument("--workdir", help="default: <runs>/pipelines")
    sub = p.add_subparsers(dest="pipelines_cmd", required=True)

    def workdir(a) -> Path:
        return Path(a.workdir) if a.workdir else ctx.runs

    def limits():
        from .quality import Limits
        return Limits(**ctx.settings)

    def data():
        from .sources import PipelineData
        return PipelineData.load(ctx.path("pipelines_dir"))

    def drafter(a):
        from . import get_drafter
        return get_drafter(ctx.provider_name(a.provider), ctx.claude)

    def cmd_check(a) -> int:
        from .review import run
        r = run(data(), drafter(a), workdir(a), limits())
        k = r["kpis"]
        print(f"{r['check_id']}: {k['late_or_failed']} of {k['pipelines']} pipelines late or failed, "
              f"{k['failing_checks']} of {k['checks']} checks failing; cause traced for {k['traced']}, not established "
              f"for {k['not_established']}; {k['reports_affected']} report(s) affected; {len(r['reruns'])} rerun(s) and "
              f"{len(r['notices'])} notice(s) proposed, {len(r['rejected_drafts'])} draft(s) rejected by validation.")
        print(f"Report: {workdir(a) / 'report.html'}  (nothing was rerun or sent; each item waits for approval)")
        return 0

    def cmd_evaluate(a) -> int:
        from .review import evaluate, run
        out = workdir(a)
        r = run(data(), drafter(a), out, limits())
        ev = evaluate(r, read_data(ctx.path("pipelines_dir") / "labels.json"), ctx.gates)
        (out / "evaluation.md").write_text(ev["report_md"], encoding="utf-8")
        print(ev["report_md"])
        return 0 if ev["passed"] else 1

    def cmd_decide(a) -> int:
        from .review import decide
        entry = decide(workdir(a), a.item, a.by, not a.reject, read_data(ctx.source("team_directory")), a.note or "")
        print(json.dumps(entry, indent=2))
        return 0

    def cmd_status(a) -> int:
        from .review import status
        print(json.dumps(status(workdir(a)), indent=2, ensure_ascii=False))
        return 0

    c = sub.add_parser("check", help="Run quality checks, trace failures upstream, propose reruns and notices")
    c.add_argument("--provider", choices=PROVIDERS)
    c.set_defaults(fn=cmd_check)
    e = sub.add_parser("evaluate", help="Check, then score against labels and pilot gates")
    e.add_argument("--provider", choices=PROVIDERS)
    e.set_defaults(fn=cmd_evaluate)
    d = sub.add_parser("decide", help="Approve or reject a notice (Data platform) or a rerun (owning team)")
    d.add_argument("item")
    d.add_argument("--by", required=True)
    d.add_argument("--reject", action="store_true")
    d.add_argument("--note")
    d.set_defaults(fn=cmd_decide)
    s = sub.add_parser("status", help="Notices, reruns and decisions for the latest check")
    s.set_defaults(fn=cmd_status)
