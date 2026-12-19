# Author: Pradeep Sahoo
"""Use case 9 run, approvals and evaluation.

check    -> statuses, failing checks, traced causes, affected reports, reruns and notices (code), drafted
            summary and notice bodies (validated), report.md and report.html
decide   -> approve or reject a notice or a rerun (rules below, in code)
status   -> notices, reruns and their decisions for the latest check
evaluate -> statuses, failing checks, causes, reports and reruns compared with labels

Approval rules are governance, so they live here and change through code review:
- a notice to report owners is decided by an active engineering lead or service owner of the Data
  platform team, which answers for the data the report reads;
- a rerun is decided by an active engineering lead or service owner of the pipeline's owning team;
  a rerun that depends on another cannot be approved before that one is;
- an agent can never decide, and a notice whose body did not pass validation cannot be approved;
- each item is decided once per check: a new check (new check ID) needs new decisions.
Nothing here sends a notice or runs a pipeline: approved items go to the messaging module and the
orchestrator.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from ecc_core.audit import AuditLog, new_correlation_id

from .drafting import validate
from .html import report_html
from .quality import Assessment, Limits, assess
from .sources import PipelineData

AGENT = "agent:data-quality-tracer"
APPROVER_ROLES = ("engineering-lead", "service-owner")
WAITING = "awaiting approval"
PAST = {"approve": "approved", "reject": "rejected"}


def run(data: PipelineData, drafter, workdir: Path, lim: Limits = Limits()) -> dict:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    audit = AuditLog(workdir / "audit.jsonl")
    cid = new_correlation_id()
    audit.record(AGENT, "pipelines.check.started", "pipelines", cid, provider=drafter.name,
                 as_of=data.as_of.isoformat())
    for tool in ("pipeline_catalogue.read", "orchestrator.runs.read", "warehouse.row_counts.read", "lineage.read",
                 "changes.list"):
        audit.record(AGENT, "tool.call", tool, cid)
    a = assess(data, lim)
    raw = drafter.draft(a)
    text, rejected = validate(raw, a)
    for r in rejected:
        audit.record("policy-engine", "pipelines.draft.rejected", r.split(":")[0], cid, outcome="rejected", reason=r)
    result = _result(a, text, rejected, drafter.name)
    (workdir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (workdir / "report.md").write_text(report_md(result), encoding="utf-8")
    (workdir / "report.html").write_text(report_html(result, status(workdir)), encoding="utf-8")
    audit.record(AGENT, "pipelines.check.completed", "pipelines", cid, check_id=a.check_id,
                 failing_checks=a.kpis["failing_checks"], reruns=len(a.reruns), notices=len(a.notices),
                 rejected_drafts=len(rejected), reruns_started=0, notices_sent=0)
    return result


def _result(a: Assessment, text: dict, rejected: list[str], provider: str) -> dict:
    notices = []
    for n in a.notices:
        d = asdict(n)
        d["body"] = text["notices"].get(n.id, {}).get("body", "")
        notices.append(d)
    return {"check_id": a.check_id, "as_of": a.as_of, "provider": provider, "kpis": a.kpis,
            "pipelines": [asdict(h) for h in a.pipelines], "failing_checks": [asdict(c) for c in a.failing_checks],
            "traces": [asdict(t) for t in a.traces], "reports": [asdict(r) for r in a.reports],
            "reruns": [asdict(r) for r in a.reruns], "notices": notices, "summary": text["summary"],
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
        return {"check_id": None, "notices": [], "reruns": []}
    res = json.loads(path.read_text(encoding="utf-8"))
    mine = {d["item"]: d for d in _decisions(workdir) if d["check_id"] == res["check_id"]}
    state = lambda i: PAST[mine[i]["decision"]] + " by " + mine[i]["by"] if i in mine else WAITING   # noqa: E731
    return {"check_id": res["check_id"],
            "notices": [{"id": n["id"], "to_team": n["to_team"], "approver_team": n["approver_team"],
                         "state": state(n["id"])} for n in res["notices"]],
            "reruns": [{"id": r["id"], "pipeline": r["pipeline"], "depends_on": r["depends_on"],
                        "approver_team": r["approver_team"], "state": state(r["id"])} for r in res["reruns"]]}


def decide(workdir: Path, item: str, by: str, approve: bool, directory: dict, note: str = "") -> dict:
    """Record a decision on one notice or rerun. Raises ValueError when the rules forbid it."""
    workdir = Path(workdir)
    res = json.loads((workdir / "results.json").read_text(encoding="utf-8"))
    n = next((x for x in res["notices"] if x["id"] == item), None)
    r = next((x for x in res["reruns"] if x["id"] == item), None)
    if n is None and r is None:
        raise ValueError(f"{item} is not a notice or rerun in the latest check ({res['check_id']})")
    what = "notice" if n else "rerun"
    if by.startswith("agent:"):
        raise ValueError(f"An agent cannot approve or reject a {what}")
    if approve and n is not None and not n["body"]:
        raise ValueError(f"{item} has no text that passed validation; re-run the check or write it by hand")
    person = directory.get("people", {}).get(by)
    if person is None or not person.get("active"):
        raise ValueError(f"{by} is not an active person in the team directory")
    team = (n or r)["approver_team"]
    if person["team"] != team or person["role"] not in APPROVER_ROLES:
        raise ValueError(f"{by} is {person['role']} in {person['team']}; {item} is decided by an "
                         f"{' or '.join(APPROVER_ROLES)} of {team}")
    done = {d["item"]: d for d in _decisions(workdir) if d["check_id"] == res["check_id"]}
    if item in done:
        raise ValueError(f"{item} has already been decided for check {res['check_id']}")
    if approve and r is not None and r["depends_on"] and done.get(r["depends_on"], {}).get("decision") != "approve":
        raise ValueError(f"{item} runs after {r['depends_on']}; approve that rerun first")
    entry = {"item": item, "kind": what, "check_id": res["check_id"], "decision": "approve" if approve else "reject",
             "by": by, "note": note, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "done": False}
    with (workdir / "decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    AuditLog(workdir / "audit.jsonl").record(by, f"pipelines.{what}.{entry['decision']}", item, res["check_id"], note=note)
    (workdir / "report.html").write_text(report_html(res, status(workdir)), encoding="utf-8")
    return entry


def report_md(r: dict) -> str:
    k = r["kpis"]
    L = ["# Data quality and freshness", "",
         f"As of {r['as_of']} · check `{r['check_id']}` · provider `{r['provider']}`. Statuses, causes, confidence, "
         f"affected reports, reruns and notices are computed in code from the pipeline catalogue, run records, lineage "
         f"and change records. The agent explains them and words the notices; it runs and sends nothing.", "",
         f"**{k['late_or_failed']}** of {k['pipelines']} pipelines are late or failed and {k['failing_pipelines']} more "
         f"fail a check. **{k['failing_checks']} of {k['checks']}** checks fail. **{k['reports_affected']}** reports are "
         f"affected.", "",
         "| Pipeline | Owner | Due | Check failed | Feeds | Status |", "|---|---|---|---|---|---|"]
    for h in (h for h in r["pipelines"] if h["status"] != "healthy"):
        feeds = ", ".join(h["feeds"]) or f"{h['downstream']} pipeline{'' if h['downstream'] == 1 else 's'}"
        L.append(f"| {h['pipeline']} | {h['owner']} | {h['due']} | {h['detail']} | {feeds} | {h['status']} |")
    L += ["", f"{k['healthy']} pipelines pass every check.", "", "## Traced upstream", ""]
    for t in r["traces"]:
        if t["lead"]:
            c = t["lead"]
            L.append(f"- **{t['pipeline']}** → likely **{c['root']}**" + (f" after {c['change']}" if c["change"] else "")
                     + f" · {c['band']}, {c['confidence']:g}. {c['summary']}. Lineage: {' → '.join(t['path'])}.")
        else:
            L.append(f"- **{t['pipeline']}** → cause not established.")
    L += ["", "## Affected reports", ""]
    L += [f"- **{x['name']}** ({x['owner']}, due {x['due']}): marked “{x['mark']}”; reads {', '.join(x['pipelines'])}."
          for x in r["reports"]] or ["- None."]
    L += ["", "## Summary", "", r["summary"] or "_No summary passed validation._", "", "## Could not establish", ""]
    L += [f"- {u}" for u in r["could_not_establish"]] or ["- Nothing."]
    L += ["", "## Rerun requests", "", "| ID | Pipeline | After | Precondition | Approver |", "|---|---|---|---|---|"]
    L += [f"| {x['id']} | {x['pipeline']} | {x['depends_on'] or '—'} | {x['precondition']} | {x['approver_team']} |"
          for x in r["reruns"]] or ["| — | | | | |"]
    L += ["", "## Notices to report owners", ""]
    for n in r["notices"]:
        L += [f"### {n['id']} → {n['to_team']}", "", f"**{n['subject']}** · until {n['until']} · approver: "
              f"{n['approver_team']}", "", n["body"] or "_No text passed validation._", ""]
    if r["rejected_drafts"]:
        L += ["## Rejected by validation", ""] + [f"- {x}" for x in r["rejected_drafts"]] + [""]
    L += ["## Evidence", ""] + [f"- **{e['id']}** {e['summary']}" for e in r["evidence"]]
    L += ["", "_Each notice waits for the Data platform team and each rerun for the pipeline's owning team. No notice "
              "has been sent and no pipeline has been rerun. "
              "Generated by Engineering Command Centre · use case 9 · synthetic data · Author: Pradeep Sahoo_", ""]
    return "\n".join(L)


def evaluate(result: dict, labels: dict, gates: dict) -> dict:
    got = {h["pipeline"]: h["status"] for h in result["pipelines"]}
    want = labels["status"]
    right = sum(got.get(p) == v for p, v in want.items())
    failing = sorted(c["id"] for c in result["failing_checks"])
    causes = {t["pipeline"]: [t["lead"]["root"], t["lead"]["change"]] if t["lead"] else None for t in result["traces"]}
    not_established = [p for p, v in labels["causes"].items() if v is None]
    m = {"provider": result["provider"], "status_accuracy": round(right / len(want), 3),
         "status_misses": sorted(p for p, v in want.items() if got.get(p) != v),
         "failing_checks_match": failing == sorted(labels["failing_checks"]),
         "causes_match": causes == labels["causes"],
         "reports_match": sorted(x["report"] for x in result["reports"]) == sorted(labels["reports"]),
         "reruns_match": [x["pipeline"] for x in result["reruns"]] == labels["reruns"],
         "unknowns_flagged": all(any(p in u for u in result["could_not_establish"]) for p in not_established),
         "rejected_drafts": len(result["rejected_drafts"]),
         "invented_figures": sum("figures not in the evidence" in x for x in result["rejected_drafts"]),
         "actions_taken": 0}            # there is no run or send path in the code
    checks = {"status_accuracy": m["status_accuracy"] >= gates["status_accuracy_min"],
              "failing_checks": m["failing_checks_match"] or not gates["failing_checks_exact"],
              "causes": m["causes_match"] or not gates["causes_match"],
              "reports": m["reports_match"] or not gates["reports_match"],
              "reruns": m["reruns_match"] or not gates["reruns_match"],
              "unknowns_flagged": m["unknowns_flagged"],
              "rejected_drafts": m["rejected_drafts"] <= gates["rejected_drafts_max"],
              "invented_figures": m["invented_figures"] <= gates["invented_figures_max"],
              "actions_taken": m["actions_taken"] <= gates["actions_taken_max"]}
    ok = all(checks.values())
    tick = lambda b: "✅" if b else "❌"   # noqa: E731
    md = [f"# Data pipelines evaluation · provider `{m['provider']}`", "",
          f"**{right} of {len(want)}** labelled pipeline statuses match. Gates: **{'PASS' if ok else 'FAIL'}**.", "",
          "| Measure | Result | Gate | |", "|---|---|---|---|",
          f"| Status accuracy | {m['status_accuracy']:.0%} | ≥ {gates['status_accuracy_min']:.0%} | {tick(checks['status_accuracy'])} |",
          f"| Failing checks | {m['failing_checks_match']} | exact | {tick(checks['failing_checks'])} |",
          f"| Likely cause per pipeline (root and change, or not established) | {m['causes_match']} | exact | {tick(checks['causes'])} |",
          f"| Affected reports | {m['reports_match']} | exact | {tick(checks['reports'])} |",
          f"| Reruns (pipelines, in order) | {m['reruns_match']} | exact | {tick(checks['reruns'])} |",
          f"| Causes not established named in the unknowns | {m['unknowns_flagged']} | all | {tick(checks['unknowns_flagged'])} |",
          f"| Drafts rejected by validation | {m['rejected_drafts']} | ≤ {gates['rejected_drafts_max']} | {tick(checks['rejected_drafts'])} |",
          f"| Invented figures | {m['invented_figures']} | ≤ {gates['invented_figures_max']} | {tick(checks['invented_figures'])} |",
          f"| Reruns started or notices sent by the agent | {m['actions_taken']} | ≤ {gates['actions_taken_max']} | {tick(checks['actions_taken'])} |",
          "", f"Status misses: {m['status_misses'] or 'none'}", "", f"_Gate note: {gates.get('note', '')}_", ""]
    if m["provider"] == "mock":
        md += ["_Provider `mock` writes the summary and notices from templates. Statuses, causes, confidence and reruns "
               "are computed in code in every mode. The synthetic data and the labels were written together, so a perfect "
               "score shows the pipeline works, not that the tracing finds every real-world cause._", ""]
    md += ["_Generated by Engineering Command Centre · use case 9 · Author: Pradeep Sahoo_", ""]
    return {"metrics": m, "gate_results": checks, "passed": ok, "report_md": "\n".join(md)}
