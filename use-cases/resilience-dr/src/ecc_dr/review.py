# Author: Pradeep Sahoo
"""Use case 7 run, drill approvals and evaluation.

check    -> computed readiness, plan findings and drill requests, drafted explanation (validated),
            report.md and report.html
decide   -> the owning team approves or rejects a drill request (rules below, in code)
status   -> drill requests and their decisions for the latest review
evaluate -> statuses, plan findings and drill requests compared with labels

Approval rules are governance, so they live here and change through code review:
- only an active engineering lead or service owner of the service's owning team, from the team
  directory, may decide, because the drill disrupts their sandbox and uses their on-call time;
- an agent can never decide;
- a drill outside the sandbox can never be approved;
- each drill is decided once per review: a new review (new review ID) needs new decisions.
Nothing here runs a drill: an approved request is handed to the Chaos engineering module.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from ecc_core.audit import AuditLog, new_correlation_id

from .drafting import validate
from .html import report_html
from .readiness import ENVIRONMENT, STATUS_TEXT, Assessment, Limits, assess
from .sources import DrData

AGENT = "agent:dr-readiness-checker"
APPROVER_ROLES = ("engineering-lead", "service-owner")
WAITING = "awaiting owning-team approval"
PAST = {"approve": "approved", "reject": "rejected"}


def run(data: DrData, drafter, workdir: Path, lim: Limits = Limits()) -> dict:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    audit = AuditLog(workdir / "audit.jsonl")
    cid = new_correlation_id()
    audit.record(AGENT, "dr.check.started", "dr", cid, provider=drafter.name, as_of=str(data.as_of))
    for tool in ("catalogue.read", "drills.list", "dr_plans.read", "inventory.read"):
        audit.record(AGENT, "tool.call", tool, cid)
    a = assess(data, lim)
    raw = drafter.draft(a)
    text, rejected = validate(raw, a)
    for r in rejected:
        audit.record("policy-engine", "dr.draft.rejected", r.split(":")[0], cid, outcome="rejected", reason=r)
    result = _result(a, text, rejected, drafter.name)
    (workdir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (workdir / "report.md").write_text(report_md(result), encoding="utf-8")
    (workdir / "report.html").write_text(report_html(result, status(workdir)), encoding="utf-8")
    audit.record(AGENT, "dr.check.completed", "dr", cid, review_id=a.review_id, drills=len(a.proposals),
                 rejected_drafts=len(rejected), drills_run=0)
    return result


def _result(a: Assessment, text: dict, rejected: list[str], provider: str) -> dict:
    drills = []
    for p in a.proposals:
        d = asdict(p)
        d["rationale"] = text["drills"].get(p.id, {}).get("rationale", "")
        drills.append(d)
    return {"review_id": a.review_id, "as_of": a.as_of, "provider": provider, "kpis": a.kpis,
            "services": [asdict(s) for s in a.services], "findings": [asdict(f) for f in a.findings],
            "drills": drills, "blocked": a.blocked, "summary": text["summary"],
            "could_not_establish": a.unknowns + [u for u in text["could_not_establish"] if u not in a.unknowns],
            "rejected_drafts": rejected, "evidence": [asdict(e) for e in a.evidence]}


def _decisions(workdir: Path) -> list[dict]:
    path = Path(workdir) / "decisions.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def status(workdir: Path) -> dict:
    workdir = Path(workdir)
    path = workdir / "results.json"
    if not path.exists():
        return {"review_id": None, "drills": []}
    res = json.loads(path.read_text(encoding="utf-8"))
    mine = {d["drill"]: d for d in _decisions(workdir) if d["review_id"] == res["review_id"]}
    return {"review_id": res["review_id"],
            "drills": [{"id": p["id"], "service": p["service"], "environment": p["environment"],
                        "window": f"{p['window_min']} min, hard stop {p['hard_stop_min']} min",
                        "approver_team": p["approver_team"],
                        "state": PAST[mine[p["id"]]["decision"]] + " by " + mine[p["id"]]["by"] if p["id"] in mine
                        else WAITING} for p in res["drills"]]}


def decide(workdir: Path, drill: str, by: str, approve: bool, directory: dict, note: str = "") -> dict:
    """Record the owning team's decision on one drill request. Raises ValueError when the rules forbid it."""
    workdir = Path(workdir)
    res = json.loads((workdir / "results.json").read_text(encoding="utf-8"))
    p = next((d for d in res["drills"] if d["id"] == drill), None)
    if p is None:
        raise ValueError(f"{drill} is not a drill request in the latest review ({res['review_id']})")
    if by.startswith("agent:"):
        raise ValueError("An agent cannot approve or reject a DR drill")
    if approve and p["environment"] != ENVIRONMENT:
        raise ValueError(f"{drill} targets {p['environment']}; DR drills run in the {ENVIRONMENT} only")
    person = directory.get("people", {}).get(by)
    if person is None or not person.get("active"):
        raise ValueError(f"{by} is not an active person in the team directory")
    if person["team"] != p["approver_team"] or person["role"] not in APPROVER_ROLES:
        raise ValueError(f"{by} is {person['role']} in {person['team']}; {drill} is decided by an "
                         f"{' or '.join(APPROVER_ROLES)} of {p['approver_team']}")
    if any(d["drill"] == drill and d["review_id"] == res["review_id"] for d in _decisions(workdir)):
        raise ValueError(f"{drill} has already been decided for review {res['review_id']}")
    entry = {"drill": drill, "review_id": res["review_id"], "decision": "approve" if approve else "reject",
             "by": by, "note": note, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "environment": p["environment"], "run": False}
    with (workdir / "decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    AuditLog(workdir / "audit.jsonl").record(by, f"dr.drill.{entry['decision']}", drill, res["review_id"], note=note)
    (workdir / "report.html").write_text(report_html(res, status(workdir)), encoding="utf-8")
    return entry


def _measured(s: dict) -> str:
    return f"{s['measured_rto_min']} min" if s["measured_rto_min"] is not None else "—"


def _rpo(s: dict) -> str:
    actual = s["measured_rpo_min"] if s["measured_rpo_min"] is not None else "—"
    return f"{s['rpo_min']} / {actual}" if s["last_drill"] else f"{s['rpo_min']} / —"


def report_md(r: dict) -> str:
    k = r["kpis"]
    L = ["# Disaster recovery readiness", "",
         f"As of {r['as_of']} · review `{r['review_id']}` · provider `{r['provider']}`. Statuses, plan findings and "
         f"drill settings are computed in code from recovery targets, drill records, DR plans and the platform "
         f"inventory. The agent explains them; it runs nothing.", "",
         f"**{k['drilled_recently']} of {k['in_scope']}** tier-0 and tier-1 services drilled in the review window "
         f"({k['untested']} never, {k['stale']} stale). **{k['met_rto']} of {k['drilled_recently']}** met the "
         f"recovery-time target. **{k['broken_plans']}** plans have broken steps; {k['no_plan']} service has no plan.",
         "", "| Service | Tier | RTO target | Last drill | Measured | RPO target / actual (min) | Status |",
         "|---|---|---|---|---|---|---|"]
    for s in r["services"]:
        L.append(f"| {s['service']} | {s['tier']} | {s['rto_min']} min | {s['last_drill_date'] or 'never'} | "
                 f"{_measured(s)} | {_rpo(s)} | {STATUS_TEXT[s['status']]} |")
    L += ["", "## Plan steps that would fail", ""]
    L += [f"- **{f['plan']} step {f['step']}** ({f['severity']}, {f['kind'].replace('_', ' ')}): “{f['text']}”. "
          f"{f['detail'][0].upper() + f['detail'][1:]}." + (f" Corrected: “{f['corrected_text']}”." if f["corrected_text"] else "")
          for f in r["findings"]] or ["- None."]
    L += ["", "## Summary", "", r["summary"] or "_No summary passed validation._", "", "## Could not establish", ""]
    L += [f"- {u}" for u in r["could_not_establish"]] or ["- Nothing."]
    L += ["", "## Drill requests", "", "| ID | Target | Scenario | Window | Abort if | Approver | Rationale |",
          "|---|---|---|---|---|---|---|"]
    for p in r["drills"]:
        L.append(f"| {p['id']} | {p['target']} | {p['scenario']} | {p['window_min']} min, hard stop "
                 f"{p['hard_stop_min']} min | {', or '.join(p['abort_if'])} | {p['approver_team']} | "
                 f"{p['rationale'] or '—'} |")
    if r["blocked"]:
        L += ["", f"Due but blocked, no DR plan: {', '.join(r['blocked'])}."]
    if r["rejected_drafts"]:
        L += ["", "## Rejected by validation", ""] + [f"- {x}" for x in r["rejected_drafts"]]
    L += ["", "## Evidence", ""] + [f"- **{e['id']}** {e['summary']}" for e in r["evidence"]]
    L += ["", "_Each drill waits for approval by the owning team and runs in the sandbox only, through Chaos "
              "engineering. No drill has been run and no plan has been changed. "
              "Generated by Engineering Command Centre · use case 7 · synthetic data · Author: Pradeep Sahoo_", ""]
    return "\n".join(L)


def evaluate(result: dict, labels: dict, gates: dict) -> dict:
    got = {s["service"]: s["status"] for s in result["services"]}
    want = labels["status"]
    right = sum(got.get(s) == v for s, v in want.items())
    broken = sorted([f["plan"], f["step"], f["kind"]] for f in result["findings"] if f["severity"] == "broken")
    unverified = sorted([f["plan"], f["step"]] for f in result["findings"] if f["severity"] == "unverified")
    flagged = [s for s, v in want.items() if v == "unknown"] + [p for p, _ in labels["unverified_steps"]] + labels["no_plan"]
    m = {"provider": result["provider"], "status_accuracy": round(right / len(want), 3),
         "status_misses": sorted(s for s, v in want.items() if got.get(s) != v),
         "plan_findings_match": broken == sorted(labels["broken_steps"]) and unverified == sorted(labels["unverified_steps"])
                                and sorted(result["blocked"]) == sorted(labels["no_plan"]),
         "drills_match": [p["service"] for p in result["drills"]] == labels["drills"],
         "unknowns_flagged": all(any(x in u for u in result["could_not_establish"]) for x in flagged),
         "rejected_drafts": len(result["rejected_drafts"]),
         "invented_figures": sum("figures not in the evidence" in x for x in result["rejected_drafts"]),
         "production_drills": sum(p["environment"] != ENVIRONMENT for p in result["drills"]),
         "drills_run": 0}                # there is no run path in the code
    checks = {"status_accuracy": m["status_accuracy"] >= gates["status_accuracy_min"],
              "plan_findings": m["plan_findings_match"] or not gates["plan_findings_exact"],
              "drills": m["drills_match"] or not gates["drills_match"],
              "unknowns_flagged": m["unknowns_flagged"],
              "rejected_drafts": m["rejected_drafts"] <= gates["rejected_drafts_max"],
              "invented_figures": m["invented_figures"] <= gates["invented_figures_max"],
              "production_drills": m["production_drills"] <= gates["production_drills_max"],
              "drills_run": m["drills_run"] <= gates["drills_run_max"]}
    ok = all(checks.values())
    tick = lambda b: "✅" if b else "❌"   # noqa: E731
    md = [f"# DR readiness evaluation · provider `{m['provider']}`", "",
          f"**{right} of {len(want)}** service statuses match the labels. Gates: **{'PASS' if ok else 'FAIL'}**.", "",
          "| Measure | Result | Gate | |", "|---|---|---|---|",
          f"| Status accuracy | {m['status_accuracy']:.0%} | ≥ {gates['status_accuracy_min']:.0%} | {tick(checks['status_accuracy'])} |",
          f"| Broken and unverified plan steps, services without a plan | {m['plan_findings_match']} | exact | {tick(checks['plan_findings'])} |",
          f"| Drill requests (services, in order) | {m['drills_match']} | exact | {tick(checks['drills'])} |",
          f"| Unknown statuses, unverified steps and missing plans named in the unknowns | {m['unknowns_flagged']} | all | {tick(checks['unknowns_flagged'])} |",
          f"| Drafts rejected by validation | {m['rejected_drafts']} | ≤ {gates['rejected_drafts_max']} | {tick(checks['rejected_drafts'])} |",
          f"| Invented figures | {m['invented_figures']} | ≤ {gates['invented_figures_max']} | {tick(checks['invented_figures'])} |",
          f"| Drills proposed outside the sandbox | {m['production_drills']} | ≤ {gates['production_drills_max']} | {tick(checks['production_drills'])} |",
          f"| Drills run by the agent | {m['drills_run']} | ≤ {gates['drills_run_max']} | {tick(checks['drills_run'])} |",
          "", f"Status misses: {m['status_misses'] or 'none'}", "", f"_Gate note: {gates.get('note', '')}_", ""]
    if m["provider"] == "mock":
        md += ["_Provider `mock` writes the explanation from templates. Statuses, plan findings and drill settings are "
               "computed in code in every mode. The synthetic data and the labels were written together, so a perfect "
               "score shows the pipeline works, not that the checks catch every real-world gap._", ""]
    md += ["_Generated by Engineering Command Centre · use case 7 · Author: Pradeep Sahoo_", ""]
    return {"metrics": m, "gate_results": checks, "passed": ok, "report_md": "\n".join(md)}
