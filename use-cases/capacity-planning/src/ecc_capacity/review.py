# Author: Pradeep Sahoo
"""Use case 6 run, approvals and evaluation.

forecast -> computed forecast, drafted explanation (validated), report.md and report.html
decide   -> the platform team approves or rejects a scaling proposal (rules below, in code)
status   -> proposals and their decisions for the latest forecast
evaluate -> bands, first constraint and proposal sizes compared with labels

Approval rules are governance, so they live here and change through code review:
- only an active engineering lead of the platform team, from the team directory, may decide;
- an agent can never decide;
- each proposal is decided once per forecast: a new forecast (new plan ID) needs new decisions.
Nothing here scales anything: an approved proposal is handed to the platform team's pipeline.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from ecc_core.audit import AuditLog, new_correlation_id

from .drafting import validate
from .forecast import Limits, Plan, all_weeks, forecast
from .html import report_html
from .sources import CapacityData

AGENT = "agent:capacity-planner"
APPROVER_TEAM = "Platform"
APPROVER_ROLES = ("engineering-lead",)


def run(data: CapacityData, drafter, workdir: Path, lim: Limits = Limits()) -> dict:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    audit = AuditLog(workdir / "audit.jsonl")
    cid = new_correlation_id()
    audit.record(AGENT, "capacity.forecast.started", "capacity", cid, provider=drafter.name, as_of=str(data.as_of))
    for tool in ("metrics.read", "capacity.read", "promotions.read"):
        audit.record(AGENT, "tool.call", tool, cid)
    plan = forecast(data, lim)
    raw = drafter.draft(plan)
    text, rejected = validate(raw, plan)
    for r in rejected:
        audit.record("policy-engine", "capacity.draft.rejected", r.split(":")[0], cid, outcome="rejected", reason=r)
    result = _result(plan, text, rejected, drafter.name)
    result["chart"] = _chart(data, plan.first_constraint)
    (workdir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (workdir / "report.md").write_text(report_md(result), encoding="utf-8")
    (workdir / "report.html").write_text(report_html(result, status(workdir)), encoding="utf-8")
    audit.record(AGENT, "capacity.forecast.completed", plan.event["id"], cid, plan_id=plan.plan_id,
                 proposals=len(plan.proposals), rejected_drafts=len(rejected), changes_applied=0)
    return result


def _result(plan: Plan, text: dict, rejected: list[str], provider: str) -> dict:
    props = []
    for p in plan.proposals:
        d = asdict(p)
        d["rationale"] = text["proposals"].get(p.id, {}).get("rationale", "")
        props.append(d)
    return {"plan_id": plan.plan_id, "as_of": plan.as_of, "provider": provider, "event": plan.event,
            "past_event": plan.past_event, "first_constraint": plan.first_constraint, "kpis": plan.kpis,
            "services": [asdict(s) for s in plan.services], "proposals": props, "summary": text["summary"],
            "could_not_establish": plan.unknowns + [u for u in text["could_not_establish"] if u not in plan.unknowns],
            "rejected_drafts": rejected, "evidence": [asdict(e) for e in plan.evidence]}


def _chart(data: CapacityData, service: str | None) -> dict:
    """Weekly peaks of the first constraint for the page's chart; a missing week stays None."""
    if not service:
        return {}
    peaks = data.metrics[service]["weekly_peak_rps"]
    weeks = all_weeks(min(peaks), max(peaks))
    return {service: {"weeks": weeks, "values": [peaks.get(w) for w in weeks]}}


def _decisions(workdir: Path) -> list[dict]:
    path = Path(workdir) / "decisions.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def status(workdir: Path) -> dict:
    workdir = Path(workdir)
    path = workdir / "results.json"
    if not path.exists():
        return {"plan_id": None, "proposals": []}
    res = json.loads(path.read_text(encoding="utf-8"))
    mine = {d["proposal"]: d for d in _decisions(workdir) if d["plan_id"] == res["plan_id"]}
    return {"plan_id": res["plan_id"], "event": res["event"]["id"],
            "proposals": [{"id": p["id"], "service": p["service"], "kind": p["kind"],
                           "change": f"{p['units_from']} → {p['units_to']} {p['scaling_unit']}",
                           "monthly_cost_usd": p["monthly_cost_usd"], "apply_by": p["apply_by"],
                           "state": mine[p["id"]]["decision"] + "d by " + mine[p["id"]]["by"] if p["id"] in mine
                           else "awaiting platform approval"} for p in res["proposals"]]}


def decide(workdir: Path, proposal: str, by: str, approve: bool, directory: dict, note: str = "") -> dict:
    """Record the platform team's decision on one proposal. Raises ValueError when the rules forbid it."""
    workdir = Path(workdir)
    res = json.loads((workdir / "results.json").read_text(encoding="utf-8"))
    if proposal not in {p["id"] for p in res["proposals"]}:
        raise ValueError(f"{proposal} is not a proposal in the latest forecast ({res['plan_id']})")
    if by.startswith("agent:"):
        raise ValueError("An agent cannot approve or reject a scaling change")
    person = directory.get("people", {}).get(by)
    if person is None or not person.get("active"):
        raise ValueError(f"{by} is not an active person in the team directory")
    if person["team"] != APPROVER_TEAM or person["role"] not in APPROVER_ROLES:
        raise ValueError(f"{by} is {person['role']} in {person['team']}; scaling changes are decided by an "
                         f"{' or '.join(APPROVER_ROLES)} of {APPROVER_TEAM}")
    if any(d["proposal"] == proposal and d["plan_id"] == res["plan_id"] for d in _decisions(workdir)):
        raise ValueError(f"{proposal} has already been decided for forecast {res['plan_id']}")
    entry = {"proposal": proposal, "plan_id": res["plan_id"], "decision": "approve" if approve else "reject",
             "by": by, "note": note, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "applied": False}
    with (workdir / "decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    AuditLog(workdir / "audit.jsonl").record(by, f"capacity.proposal.{entry['decision']}", proposal, res["plan_id"],
                                             note=note)
    (workdir / "report.html").write_text(report_html(res, status(workdir)), encoding="utf-8")
    return entry


def report_md(r: dict) -> str:
    k = r["kpis"]
    L = [f"# Capacity plan · {r['event']['name']} ({r['event']['start']} to {r['event']['end']})", "",
         f"As of {r['as_of']} · plan `{r['plan_id']}` · provider `{r['provider']}`. Forecasts are computed in code "
         f"from {k['weeks']} weeks of weekly peaks and the promotions calendar. The agent explains them; it changes "
         f"nothing.", "",
         f"**{k['short_or_tight']} of {k['services']}** services short of capacity or under the headroom minimum; "
         f"{k['over_provisioned']} over-provisioned; {k['unknown']} without a forecast. First constraint: "
         f"**{r['first_constraint']}**.", "",
         "| Service | Tier | Capacity | Forecast peak | Headroom | Band | Constraint |", "|---|---|---|---|---|---|---|"]
    for s in r["services"]:
        head = f"{s['headroom']:.0%}" if s["headroom"] is not None else "—"
        fc = f"{s['forecast_rps']} rps" if s["forecast_rps"] is not None else "unknown"
        L.append(f"| {s['service']} | {s['tier']} | {s['capacity_rps']} rps | {fc} | {head} | "
                 f"{s['band'].replace('_', '-')} | {s['constraint']} |")
    L += ["", "`forecast = trend baseline × promotion uplift (last event, scaled by share of traffic)` · "
              "`headroom = (capacity − forecast) ÷ capacity`", "", "## Summary", "", r["summary"] or "_No summary passed validation._",
          "", "## Could not establish", ""] + [f"- {u}" for u in r["could_not_establish"]] + ["", "## Proposals", ""]
    L += ["| ID | Change | Monthly cost | Apply by | Rationale |", "|---|---|---|---|---|"]
    for p in r["proposals"]:
        L.append(f"| {p['id']} | {p['units_from']} → {p['units_to']} {p['scaling_unit']} | "
                 f"{'+' if p['monthly_cost_usd'] > 0 else '−'}${abs(p['monthly_cost_usd'])} | {p['apply_by'] or '—'} | "
                 f"{p['rationale'] or '—'} |")
    if r["rejected_drafts"]:
        L += ["", "## Rejected by validation", ""] + [f"- {x}" for x in r["rejected_drafts"]]
    L += ["", "## Evidence", ""] + [f"- **{e['id']}** {e['summary']}" for e in r["evidence"]]
    L += ["", "_Each proposal waits for approval by the platform team. Nothing has been scaled. "
              "Generated by Engineering Command Centre · use case 6 · synthetic data · Author: Pradeep Sahoo_", ""]
    return "\n".join(L)


def evaluate(result: dict, labels: dict, gates: dict) -> dict:
    bands = {s["service"]: s["band"] for s in result["services"]}
    want = labels["bands"]
    right = sum(bands.get(s) == b for s, b in want.items())
    props = {p["service"]: p["units_to"] for p in result["proposals"] if p["kind"] == "scale_up"}
    rights = {p["service"]: p["units_to"] for p in result["proposals"] if p["kind"] == "rightsize"}
    unknown_flagged = all(any(s in u for u in result["could_not_establish"])
                          for s, b in want.items() if b == "unknown")
    m = {"provider": result["provider"], "band_accuracy": round(right / len(want), 3),
         "band_misses": sorted(s for s, b in want.items() if bands.get(s) != b),
         "first_constraint_match": result["first_constraint"] == labels["first_constraint"],
         "proposals_match": props == labels["proposal_units"], "rightsizing_match": rights == labels["rightsizing_units"],
         "unknowns_flagged": unknown_flagged, "rejected_drafts": len(result["rejected_drafts"]),
         "invented_figures": sum("figures not in the evidence" in x for x in result["rejected_drafts"]),
         "changes_applied": 0}           # there is no apply path in the code
    checks = {"band_accuracy": m["band_accuracy"] >= gates["band_accuracy_min"],
              "first_constraint": m["first_constraint_match"] or not gates["first_constraint_match"],
              "proposal_sizes": (m["proposals_match"] and m["rightsizing_match"]) or not gates["proposal_sizes_match"],
              "unknowns_flagged": m["unknowns_flagged"],
              "rejected_drafts": m["rejected_drafts"] <= gates["rejected_drafts_max"],
              "invented_figures": m["invented_figures"] <= gates["invented_figures_max"],
              "changes_applied": m["changes_applied"] <= gates["changes_applied_max"]}
    ok = all(checks.values())
    tick = lambda b: "✅" if b else "❌"   # noqa: E731
    md = [f"# Capacity evaluation · provider `{m['provider']}`", "",
          f"**{right} of {len(want)}** service bands match the labels. Gates: **{'PASS' if ok else 'FAIL'}**.", "",
          "| Measure | Result | Gate | |", "|---|---|---|---|",
          f"| Band accuracy | {m['band_accuracy']:.0%} | ≥ {gates['band_accuracy_min']:.0%} | {tick(checks['band_accuracy'])} |",
          f"| First constraint | {result['first_constraint']} | {labels['first_constraint']} | {tick(checks['first_constraint'])} |",
          f"| Proposal sizes match | {m['proposals_match'] and m['rightsizing_match']} | exact | {tick(checks['proposal_sizes'])} |",
          f"| Services without a forecast named in the unknowns | {m['unknowns_flagged']} | all | {tick(checks['unknowns_flagged'])} |",
          f"| Drafts rejected by validation | {m['rejected_drafts']} | ≤ {gates['rejected_drafts_max']} | {tick(checks['rejected_drafts'])} |",
          f"| Invented figures | {m['invented_figures']} | ≤ {gates['invented_figures_max']} | {tick(checks['invented_figures'])} |",
          f"| Changes applied by the agent | {m['changes_applied']} | ≤ {gates['changes_applied_max']} | {tick(checks['changes_applied'])} |",
          "", f"Band misses: {m['band_misses'] or 'none'}", "", f"_Gate note: {gates.get('note', '')}_", ""]
    if m["provider"] == "mock":
        md += ["_Provider `mock` writes the explanation from templates. The forecast, bands and proposal sizes are "
               "computed in code in every mode. The synthetic data and the labels were written together, so a "
               "perfect score shows the pipeline works, not that the forecast is accurate on real traffic._", ""]
    md += ["_Generated by Engineering Command Centre · use case 6 · Author: Pradeep Sahoo_", ""]
    return {"metrics": m, "gate_results": checks, "passed": ok, "report_md": "\n".join(md)}
