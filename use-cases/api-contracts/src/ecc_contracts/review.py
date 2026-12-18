# Author: Pradeep Sahoo
"""Use case 8 run, notice approvals and evaluation.

check    -> classified changes, consumer impacts, findings, migration plans and notices (code), drafted
            summary and notice bodies (validated), report.md and report.html
decide   -> the producer team approves or rejects sending a notice (rules below, in code)
status   -> notices and their decisions for the latest check
evaluate -> classifications, impacts, findings and notices compared with labels

Approval rules are governance, so they live here and change through code review:
- only an active engineering lead or service owner of the producer's team, from the team directory,
  may decide, because the producer owns the change and the migration it asks of others;
- an agent can never decide;
- a notice whose body did not pass validation cannot be approved;
- each notice is decided once per check: a new check (new check ID) needs new decisions.
Nothing here sends a notice: an approved notice is handed to the messaging module. Consumers own their
own migration.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from ecc_core.audit import AuditLog, new_correlation_id

from .checks import IMPACT_TEXT, Assessment, Limits, assess
from .drafting import validate
from .html import report_html
from .sources import ContractData

AGENT = "agent:contract-guardian"
APPROVER_ROLES = ("engineering-lead", "service-owner")
WAITING = "awaiting producer-team approval"
PAST = {"approve": "approved", "reject": "rejected"}
KIND_TEXT = {"undeclared_consumer": "undeclared consumer", "catalogue_drift": "catalogue disagrees with CI",
             "no_owner": "no owner"}


def run(data: ContractData, drafter, workdir: Path, lim: Limits = Limits()) -> dict:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    audit = AuditLog(workdir / "audit.jsonl")
    cid = new_correlation_id()
    audit.record(AGENT, "contracts.check.started", "contracts", cid, provider=drafter.name, as_of=str(data.as_of))
    for tool in ("schema_registry.read", "pull_requests.read", "traces.query", "contract_tests.read", "catalogue.read"):
        audit.record(AGENT, "tool.call", tool, cid)
    a = assess(data, lim)
    raw = drafter.draft(a)
    text, rejected = validate(raw, a)
    for r in rejected:
        audit.record("policy-engine", "contracts.draft.rejected", r.split(":")[0], cid, outcome="rejected", reason=r)
    result = _result(a, text, rejected, drafter.name)
    (workdir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (workdir / "report.md").write_text(report_md(result), encoding="utf-8")
    (workdir / "report.html").write_text(report_html(result, status(workdir)), encoding="utf-8")
    audit.record(AGENT, "contracts.check.completed", "contracts", cid, check_id=a.check_id,
                 breaking=a.kpis["breaking"], notices=len(a.notices), rejected_drafts=len(rejected), notices_sent=0)
    return result


def _result(a: Assessment, text: dict, rejected: list[str], provider: str) -> dict:
    notices = []
    for n in a.notices:
        d = asdict(n)
        d["body"] = text["notices"].get(n.id, {}).get("body", "")
        notices.append(d)
    return {"check_id": a.check_id, "as_of": a.as_of, "provider": provider, "kpis": a.kpis,
            "changes": [asdict(c) for c in a.changes], "findings": [asdict(f) for f in a.findings],
            "plans": {k: [asdict(s) for s in v] for k, v in a.plans.items()}, "notices": notices,
            "blocked": a.blocked, "summary": text["summary"],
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
        return {"check_id": None, "notices": []}
    res = json.loads(path.read_text(encoding="utf-8"))
    mine = {d["notice"]: d for d in _decisions(workdir) if d["check_id"] == res["check_id"]}
    return {"check_id": res["check_id"],
            "notices": [{"id": n["id"], "to_team": n["to_team"], "impact": n["impact"],
                         "approver_team": n["approver_team"],
                         "state": PAST[mine[n["id"]]["decision"]] + " by " + mine[n["id"]]["by"] if n["id"] in mine
                         else WAITING} for n in res["notices"]]}


def decide(workdir: Path, notice: str, by: str, approve: bool, directory: dict, note: str = "") -> dict:
    """Record the producer team's decision on one notice. Raises ValueError when the rules forbid it."""
    workdir = Path(workdir)
    res = json.loads((workdir / "results.json").read_text(encoding="utf-8"))
    n = next((x for x in res["notices"] if x["id"] == notice), None)
    if n is None:
        raise ValueError(f"{notice} is not a notice in the latest check ({res['check_id']})")
    if by.startswith("agent:"):
        raise ValueError("An agent cannot approve or reject a contract notice")
    if approve and not n["body"]:
        raise ValueError(f"{notice} has no text that passed validation; re-run the check or write it by hand")
    person = directory.get("people", {}).get(by)
    if person is None or not person.get("active"):
        raise ValueError(f"{by} is not an active person in the team directory")
    if person["team"] != n["approver_team"] or person["role"] not in APPROVER_ROLES:
        raise ValueError(f"{by} is {person['role']} in {person['team']}; {notice} is decided by an "
                         f"{' or '.join(APPROVER_ROLES)} of {n['approver_team']}, the producer team")
    if any(d["notice"] == notice and d["check_id"] == res["check_id"] for d in _decisions(workdir)):
        raise ValueError(f"{notice} has already been decided for check {res['check_id']}")
    entry = {"notice": notice, "check_id": res["check_id"], "decision": "approve" if approve else "reject",
             "by": by, "note": note, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "to_team": n["to_team"], "sent": False}
    with (workdir / "decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    AuditLog(workdir / "audit.jsonl").record(by, f"contracts.notice.{entry['decision']}", notice, res["check_id"],
                                             note=note)
    (workdir / "report.html").write_text(report_html(res, status(workdir)), encoding="utf-8")
    return entry


def _yes(v) -> str:
    return "unknown" if v is None else ("yes" if v else "no")


def report_md(r: dict) -> str:
    k = r["kpis"]
    L = ["# Contract breaking-change check", "",
         f"As of {r['as_of']} · check `{r['check_id']}` · provider `{r['provider']}`. Classifications, consumer impacts, "
         f"the migration plan and who gets a notice are computed in code from the schema registry, proposed schemas, "
         f"{k['trace_window_days']} days of traces, CI contract tests and the service catalogue. The agent explains "
         f"them and words the notices; it sends nothing.", "",
         f"Breaking: **{k['breaking']} of {k['changes']}** proposed contract changes. Their **{k['consumers']}** "
         f"consumers include **{k['affected']}** affected ({k['breaks_silently']} breaking silently, "
         f"{k['unknown_usage']} with unknown usage). **{k['tested_contracts']} of {k['contracts']}** published contracts "
         f"({k['tested_pct']}%) have a consumer contract test in CI.", "",
         "## Proposed changes", "", "| ID | Contract | Versions | Release | Pull request | Field changes | Result |",
         "|---|---|---|---|---|---|---|"]
    for c in r["changes"]:
        L.append(f"| {c['id']} | {c['contract']} ({c['kind']}) | {c['from_version']} → {c['to_version']} | {c['release']}"
                 f"{' · ' + c['change'] if c['change'] else ''} | {c['pr']} | "
                 + "; ".join(f"{f['field']}: {f['kind'].replace('_', ' ')}" for f in c["field_changes"])
                 + f" | {'**breaking**' if c['classification'] == 'breaking' else 'not breaking'} |")
    for c in (c for c in r["changes"] if c["classification"] == "breaking"):
        L += ["", f"## {c['contract']} {c['to_version']}: {c['headline']}", ""]
        L += [f"- {f['kind'].replace('_', ' ').capitalize()}: {f['detail']}." for f in c["field_changes"] if f["breaking"]]
        L += ["", "| Consumer | Owner | Declared | Reads | Contract test | Impact |", "|---|---|---|---|---|---|"]
        for x in c["consumers"]:
            reads = ", ".join(x["hit_fields"]) or ("unknown" if not x["observed"] else "none affected")
            test = ", ".join(x["tests"]) or "none" + (" (catalogue says yes)" if x["catalogue_tests"] else "")
            L.append(f"| {x['consumer']} | {x['owner'] or 'no owner'} | {'yes' if x['declared'] else '**no**'} | {reads} | "
                     f"{test} | {IMPACT_TEXT[x['impact']]} |")
        L += ["", "### Migration plan (draft)", ""]
        L += [f"{s['n']}. {s['text']} · _{s['owner']}_" for s in r["plans"][c["id"]]]
    L += ["", "## Findings", ""]
    L += [f"- **{KIND_TEXT[f['kind']]}** · {f['contract']} · {f['detail']}." for f in r["findings"]] or ["- None."]
    L += ["", "## Summary", "", r["summary"] or "_No summary passed validation._", "", "## Could not establish", ""]
    L += [f"- {u}" for u in r["could_not_establish"]] or ["- Nothing."]
    L += ["", "## Notices to consumer teams", ""]
    for n in r["notices"]:
        L += [f"### {n['id']} → {n['to_team']}", "", f"**{n['subject']}** · impact: {IMPACT_TEXT[n['impact']]} · "
              f"approver: {n['approver_team']} (producer team)", "", n["body"] or "_No text passed validation._", ""]
    if not r["notices"]:
        L += ["- None.", ""]
    if r["blocked"]:
        L += [f"Needs a notice but has no owner in the catalogue: {', '.join(r['blocked'])}.", ""]
    if r["rejected_drafts"]:
        L += ["## Rejected by validation", ""] + [f"- {x}" for x in r["rejected_drafts"]] + [""]
    L += ["## Evidence", ""] + [f"- **{e['id']}** {e['summary']}" for e in r["evidence"]]
    L += ["", "_Each notice waits for approval by the producer team and is then handed to the messaging module. No "
              "notice has been sent and no schema has been changed; consumers own their migration. "
              "Generated by Engineering Command Centre · use case 8 · synthetic data · Author: Pradeep Sahoo_", ""]
    return "\n".join(L)


def evaluate(result: dict, labels: dict, gates: dict) -> dict:
    got_class = {c["id"]: c["classification"] for c in result["changes"]}
    want_impacts = {(k, c): v for k, cons in labels["impacts"].items() for c, v in cons.items()}
    got_impacts = {(c["contract"], x["consumer"]): x["impact"] for c in result["changes"]
                   if c["contract"] in labels["impacts"] for x in c["consumers"]}
    right = sum(got_impacts.get(k) == v for k, v in want_impacts.items())
    extra = sorted(set(got_impacts) - set(want_impacts))
    breaking = sorted([c["contract"], f["field"], f["kind"]] for c in result["changes"] for f in c["field_changes"]
                      if f["breaking"])
    found = lambda kind: sorted([f["contract"], f["consumer"]] for f in result["findings"] if f["kind"] == kind)  # noqa: E731
    flagged = [c for (_, c), v in want_impacts.items() if v == "unknown"] + labels["no_owner"]
    m = {"provider": result["provider"],
         "classification_match": got_class == labels["classification"],
         "breaking_fields_match": breaking == sorted(labels["breaking_fields"]),
         "impact_accuracy": round(right / len(want_impacts), 3) if not extra else 0.0,
         "impact_misses": sorted(f"{k[0]}/{k[1]}" for k, v in want_impacts.items() if got_impacts.get(k) != v)
                          + [f"{k[0]}/{k[1]} (not labelled)" for k in extra],
         "findings_match": found("undeclared_consumer") == sorted(labels["undeclared"])
                           and found("catalogue_drift") == sorted(labels["catalogue_drift"])
                           and sorted(f["consumer"] for f in result["findings"] if f["kind"] == "no_owner")
                           == sorted(labels["no_owner"]),
         "notices_match": [n["id"] for n in result["notices"]] == labels["notices"],
         "unknowns_flagged": all(any(x in u for u in result["could_not_establish"]) for x in flagged),
         "rejected_drafts": len(result["rejected_drafts"]),
         "invented_figures": sum("figures not in the evidence" in x for x in result["rejected_drafts"]),
         "notices_sent": 0}              # there is no send path in the code
    checks = {"classification": m["classification_match"] and m["breaking_fields_match"]
                                or not gates["classification_exact"],
              "impact_accuracy": m["impact_accuracy"] >= gates["impact_accuracy_min"],
              "findings": m["findings_match"] or not gates["findings_exact"],
              "notices": m["notices_match"] or not gates["notices_match"],
              "unknowns_flagged": m["unknowns_flagged"],
              "rejected_drafts": m["rejected_drafts"] <= gates["rejected_drafts_max"],
              "invented_figures": m["invented_figures"] <= gates["invented_figures_max"],
              "notices_sent": m["notices_sent"] <= gates["notices_sent_max"]}
    ok = all(checks.values())
    tick = lambda b: "✅" if b else "❌"   # noqa: E731
    md = [f"# API contracts evaluation · provider `{m['provider']}`", "",
          f"**{right} of {len(want_impacts)}** consumer impacts match the labels. Gates: **{'PASS' if ok else 'FAIL'}**.", "",
          "| Measure | Result | Gate | |", "|---|---|---|---|",
          f"| Change classification and breaking fields | {m['classification_match'] and m['breaking_fields_match']} | exact | {tick(checks['classification'])} |",
          f"| Consumer impact accuracy | {m['impact_accuracy']:.0%} | ≥ {gates['impact_accuracy_min']:.0%} | {tick(checks['impact_accuracy'])} |",
          f"| Undeclared consumers, catalogue drift, consumers without an owner | {m['findings_match']} | exact | {tick(checks['findings'])} |",
          f"| Notices (recipients, in order) | {m['notices_match']} | exact | {tick(checks['notices'])} |",
          f"| Unknown usage and missing owners named in the unknowns | {m['unknowns_flagged']} | all | {tick(checks['unknowns_flagged'])} |",
          f"| Drafts rejected by validation | {m['rejected_drafts']} | ≤ {gates['rejected_drafts_max']} | {tick(checks['rejected_drafts'])} |",
          f"| Invented figures | {m['invented_figures']} | ≤ {gates['invented_figures_max']} | {tick(checks['invented_figures'])} |",
          f"| Notices sent by the agent | {m['notices_sent']} | ≤ {gates['notices_sent_max']} | {tick(checks['notices_sent'])} |",
          "", f"Impact misses: {m['impact_misses'] or 'none'}", "", f"_Gate note: {gates.get('note', '')}_", ""]
    if m["provider"] == "mock":
        md += ["_Provider `mock` writes the summary and notices from templates. Classifications, impacts, findings and "
               "notices are computed in code in every mode. The synthetic data and the labels were written together, so "
               "a perfect score shows the pipeline works, not that the rules catch every real-world break._", ""]
    md += ["_Generated by Engineering Command Centre · use case 8 · Author: Pradeep Sahoo_", ""]
    return {"metrics": m, "gate_results": checks, "passed": ok, "report_md": "\n".join(md)}
