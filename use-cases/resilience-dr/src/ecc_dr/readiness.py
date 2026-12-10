# Author: Pradeep Sahoo
"""Disaster recovery readiness (use case 7). Every status, finding and drill setting is decided here.

Status of each tier-0 to max_tier service, from its most recent drill record:
    untested     no drill was ever recorded
    stale        the last drill is older than drill_max_age_days
    missed_rto   measured recovery time > RTO target
    missed_rpo   measured data loss > RPO target
    unknown      the drill did not record recovery time or data loss, so compliance is not established
    meets        both measured, both within target
A plan that has never been run is untested, never compliant; a missing measurement is unknown, never met.

Plan checks, step by step, against the platform inventory and the drill records:
    retired_resource   the step uses infrastructure that a change retired (broken; corrected in code)
    failed_in_drill    the step failed in the last drill and the plan was not updated since (broken)
    unknown_resource   the step uses something the inventory does not list (unverified)

Drill proposals, at most max_drills, ranked by (tier, status, broken plan first, name). Each runs in a
sandbox only, for window_factor x RTO with a hard stop at hard_stop_factor x RTO, with the plan's steps
corrected where infrastructure was retired. The model only explains these; it cannot change them.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date

from ecc_core.evidence import Evidence
from ecc_core.safety import clean

from .sources import DrData

MAX_TIER = 1
DRILL_MAX_AGE_DAYS = 365
MAX_DRILLS = 3
WINDOW_FACTOR = 2.0
HARD_STOP_FACTOR = 3.0

ENVIRONMENT = "sandbox"          # governance: a proposed drill never targets anything else
STATUS_RANK = {"untested": 0, "missed_rto": 1, "missed_rpo": 2, "stale": 3, "unknown": 4, "meets": 5}
STATUS_TEXT = {"untested": "untested", "stale": "stale", "missed_rto": "missed RTO", "missed_rpo": "missed RPO",
               "unknown": "not established", "meets": "meets targets"}
MEASURES = ["recovery time", "data loss", "steps that failed"]


@dataclass(frozen=True)
class Limits:
    """Set in [use_cases.dr.settings] of the product configuration; defaults above."""
    max_tier: int = MAX_TIER
    drill_max_age_days: int = DRILL_MAX_AGE_DAYS
    max_drills: int = MAX_DRILLS
    window_factor: float = WINDOW_FACTOR
    hard_stop_factor: float = HARD_STOP_FACTOR


@dataclass
class ServiceReadiness:
    service: str
    tier: int
    owner: str
    rto_min: int
    rpo_min: int
    plan: str | None
    status: str                      # untested | stale | missed_rto | missed_rpo | unknown | meets
    last_drill: str | None
    last_drill_date: str | None
    age_days: int | None
    measured_rto_min: int | None
    measured_rpo_min: int | None
    met_rto: bool | None             # None: no recent drill, or recovery time not recorded
    evidence: list[str]
    drill_environment: str | None = None


@dataclass
class StepFinding:
    plan: str
    service: str
    step: int
    kind: str                        # retired_resource | failed_in_drill | unknown_resource
    severity: str                    # broken | unverified
    resource: str
    text: str
    detail: str
    corrected_text: str              # "" when code cannot correct it
    evidence: list[str]
    change: str = ""                 # the change that retired the resource


@dataclass
class DrillProposal:
    id: str
    service: str
    plan: str
    environment: str
    target: str
    scenario: str
    window_min: int
    hard_stop_min: int
    abort_if: list[str]
    measures: list[str]
    steps: list[str]
    corrected_steps: list[int]
    approver_team: str
    reason: str
    evidence: list[str]


@dataclass
class Assessment:
    review_id: str
    as_of: str
    services: list[ServiceReadiness]
    findings: list[StepFinding]
    proposals: list[DrillProposal]
    blocked: list[str]               # services that need a drill but have no plan
    unknowns: list[str]
    kpis: dict
    evidence: list[Evidence] = field(default_factory=list)


class _Book:
    def __init__(self):
        self.items: list[Evidence] = []

    def add(self, kind: str, source: str, summary: str) -> str:
        text, flags = clean(summary)
        eid = f"R{len(self.items) + 1}"
        self.items.append(Evidence(eid, kind, source, text, flags))
        return eid


def _status(t: dict, drill: dict | None, age: int | None, lim: Limits) -> str:
    if drill is None:
        return "untested"
    if age > lim.drill_max_age_days:
        return "stale"
    rto, rpo = drill.get("measured_rto_min"), drill.get("measured_rpo_min")
    if rto is not None and rto > t["rto_min"]:
        return "missed_rto"
    if rpo is not None and rpo > t["rpo_min"]:
        return "missed_rpo"
    if rto is None or rpo is None:
        return "unknown"
    return "meets"


def _mins(v) -> str:
    return f"{v} min" if v is not None else "not recorded"


def assess(data: DrData, lim: Limits = Limits()) -> Assessment:
    ev = _Book()
    rule = ev.add("rule", "DR policy",
                  f"Tier-0 to tier-{lim.max_tier} services need a drill at least every {lim.drill_max_age_days} days; "
                  f"a missing measurement is not established, never met. Drills run in a {ENVIRONMENT} only, for "
                  f"{lim.window_factor:g}× the RTO with a hard stop at {lim.hard_stop_factor:g}×; at most "
                  f"{lim.max_drills} drills are proposed per review")
    latest: dict[str, dict] = {}
    for d in sorted(data.drills, key=lambda d: d["date"]):
        latest[d["service"]] = d

    services: list[ServiceReadiness] = []
    unknowns: list[str] = []
    in_scope = {s: t for s, t in data.targets.items() if t["tier"] <= lim.max_tier}
    for svc, t in sorted(in_scope.items(), key=lambda kv: (kv[1]["tier"], kv[0])):
        ev_t = ev.add("target", "service catalogue",
                      f"{svc} (tier {t['tier']}, {t['owner']}): RTO {t['rto_min']} min, RPO {t['rpo_min']} min; "
                      + (f"DR plan {t['plan']}" if t["plan"] else "no DR plan"))
        d = latest.get(svc)
        age = (data.as_of - date.fromisoformat(d["date"])).days if d else None
        status = _status(t, d, age, lim)
        if d:
            ev_d = ev.add("drill", "drill records",
                          f"{d['id']} {svc} {d['date']} in {d['environment']} ({d['scenario']}), {age} days ago: "
                          f"recovered in {_mins(d['measured_rto_min'])} against an RTO of {t['rto_min']} min; data loss "
                          f"{_mins(d['measured_rpo_min'])} against an RPO of {t['rpo_min']} min"
                          + (f"; step {', '.join(map(str, d['failed_steps']))} failed" if d.get("failed_steps") else "")
                          + (f". Notes: {d['notes']}" if d.get("notes") else ""))
        else:
            ev_d = ev.add("drill", "drill records", f"{svc}: no drill on record")
        recent = d is not None and status != "stale"
        met = (d["measured_rto_min"] <= t["rto_min"]) if recent and d["measured_rto_min"] is not None else None
        services.append(ServiceReadiness(svc, t["tier"], t["owner"], t["rto_min"], t["rpo_min"], t["plan"], status,
                                         d["id"] if d else None, d["date"] if d else None, age,
                                         d["measured_rto_min"] if d else None, d["measured_rpo_min"] if d else None,
                                         met, [ev_t, ev_d, rule], d["environment"] if d else None))
        if status == "unknown":
            missing = " and ".join(x for x, k in (("recovery time", "measured_rto_min"), ("data loss", "measured_rpo_min"))
                                   if d[k] is None)
            unknowns.append(f"{svc}: drill {d['id']} recorded no {missing}, so compliance with its targets is not "
                            f"established.")
        if not t["plan"]:
            unknowns.append(f"{svc} has no DR plan, so no drill can be proposed until its owner writes one.")

    findings = _check_plans(data, in_scope, latest, ev)
    for f in findings:
        if f.severity == "unverified":
            unknowns.append(f"{f.plan} step {f.step} uses {f.resource}, which is not in the platform inventory; "
                            f"whether it exists is not established.")
    by_service = {s.service: s for s in services}
    for f in findings:
        by_service[f.service].evidence.insert(2, f.evidence[0])

    proposals, blocked = _proposals(data, services, findings, lim, ev, rule)

    recent = [s for s in services if s.last_drill and s.status != "stale"]
    kpis = {
        "in_scope": len(services), "out_of_scope": len(data.targets) - len(in_scope),
        "drilled_recently": len(recent), "untested": sum(s.status == "untested" for s in services),
        "stale": sum(s.status == "stale" for s in services),
        "met_rto": sum(bool(s.met_rto) for s in recent), "meets": sum(s.status == "meets" for s in services),
        "missed": sum(s.status in ("missed_rto", "missed_rpo") for s in services),
        "unknown": sum(s.status == "unknown" for s in services),
        "broken_plans": len({f.plan for f in findings if f.severity == "broken"}),
        "broken_steps": len({(f.plan, f.step) for f in findings if f.severity == "broken"}),
        "unverified_steps": sum(f.severity == "unverified" for f in findings),
        "no_plan": sum(not s.plan for s in services),
    }
    kpis["untested_or_stale"] = kpis["untested"] + kpis["stale"]
    summary = ev.add("readiness", "computed in code",
                     f"{kpis['in_scope']} tier-0 to tier-{lim.max_tier} services in scope; {kpis['drilled_recently']} drilled in the "
                     f"last {lim.drill_max_age_days} days and {kpis['untested_or_stale']} not: {kpis['untested']} never drilled, "
                     f"{kpis['stale']} stale; "
                     f"{kpis['met_rto']} of {kpis['drilled_recently']} met the RTO target and {kpis['meets']} met both "
                     f"targets; {kpis['broken_plans']} plans with broken steps; {kpis['no_plan']} service without a DR plan")
    for p in proposals:
        p.evidence.append(summary)
    body = json.dumps({"services": [asdict(s) for s in services], "findings": [asdict(f) for f in findings],
                       "proposals": [asdict(p) for p in proposals]}, sort_keys=True)
    review_id = "DRR-" + hashlib.sha256(body.encode()).hexdigest()[:10]
    return Assessment(review_id, str(data.as_of), services, findings, proposals, blocked, unknowns, kpis, ev.items)


def _check_plans(data: DrData, in_scope: dict, latest: dict, ev: _Book) -> list[StepFinding]:
    out: list[StepFinding] = []
    for svc, t in sorted(in_scope.items(), key=lambda kv: (kv[1]["tier"], kv[0])):
        if not t["plan"]:
            continue
        plan = data.plans.get(t["plan"])
        if plan is None:
            raise ValueError(f"{svc} names DR plan {t['plan']}, which is not in the DR plans")
        drill = latest.get(svc)
        for step in plan["steps"]:
            names = list(dict.fromkeys(step["uses"] + [r for r in data.infrastructure if r in step["text"]]))
            for r in names:
                res = data.infrastructure.get(r)
                if res is None:
                    eid = ev.add("plan_check", "DR plans and platform inventory",
                                 f"{t['plan']} step {step['n']} “{step['text']}” uses {r}, which is not in the platform "
                                 f"inventory")
                    out.append(StepFinding(t["plan"], svc, step["n"], "unknown_resource", "unverified", r, step["text"],
                                           f"{r} is not in the platform inventory", "", [eid]))
                elif res["status"] == "retired":
                    fixed = step["text"].replace(r, res["replaced_by"])
                    eid = ev.add("plan_check", "DR plans, platform inventory and change records",
                                 f"{t['plan']} step {step['n']} “{step['text']}” uses {r}, retired on {res['retired_on']} "
                                 f"by {res['change']} and replaced by {res['replaced_by']}; the step would fail in a real "
                                 f"recovery")
                    out.append(StepFinding(t["plan"], svc, step["n"], "retired_resource", "broken", r, step["text"],
                                           f"{r} was retired on {res['retired_on']} by {res['change']}; use "
                                           f"{res['replaced_by']}", fixed, [eid], res["change"]))
            if drill and step["n"] in drill.get("failed_steps", []) and plan["updated"] < drill["date"]:
                eid = ev.add("plan_check", "DR plans and drill records",
                             f"{t['plan']} step {step['n']} “{step['text']}” failed in drill {drill['id']} on "
                             f"{drill['date']}; the plan was last updated on {plan['updated']}")
                out.append(StepFinding(t["plan"], svc, step["n"], "failed_in_drill", "broken", "", step["text"],
                                       f"failed in drill {drill['id']} on {drill['date']}; plan not updated since "
                                       f"{plan['updated']}", "", [eid]))
    return out


def _proposals(data: DrData, services: list[ServiceReadiness], findings: list[StepFinding], lim: Limits,
               ev: _Book, rule: str) -> tuple[list[DrillProposal], list[str]]:
    broken = {f.service for f in findings if f.severity == "broken"}
    due = sorted((s for s in services if s.status != "meets"),
                 key=lambda s: (s.tier, STATUS_RANK[s.status], s.service not in broken, s.service))
    blocked = [s.service for s in due if not s.plan]
    out: list[DrillProposal] = []
    for s in (s for s in due if s.plan):
        if len(out) >= lim.max_drills:
            break
        plan = data.plans[s.plan]
        fixes = {f.step: f for f in findings if f.service == s.service and f.corrected_text}
        steps = [fixes[st["n"]].corrected_text if st["n"] in fixes else st["text"] for st in plan["steps"]]
        window = math.ceil(s.rto_min * lim.window_factor)
        stop = math.ceil(s.rto_min * lim.hard_stop_factor)
        abort = list(plan.get("abort_if", [])) + ["kill switch"]
        n_broken = len({f.step for f in findings if f.service == s.service and f.severity == "broken"})
        reason = f"{STATUS_TEXT[s.status]} · tier {s.tier}" + (f" · {n_broken} broken step{'s' if n_broken > 1 else ''}"
                                                              if n_broken else "")
        eid = ev.add("drill_proposal", "computed in code",
                     f"DRILL-{s.service}: {ENVIRONMENT} replica of {s.service}, scenario “{plan['scenario']}” from "
                     f"{s.plan}; window {window} min, hard stop {stop} min (RTO {s.rto_min} min × {lim.window_factor:g} "
                     f"and × {lim.hard_stop_factor:g}); abort if {', or '.join(abort)}"
                     + (f"; step {', '.join(str(n) for n in sorted(fixes))} corrected to "
                        f"{', '.join(dict.fromkeys(data.infrastructure[fixes[n].resource]['replaced_by'] for n in sorted(fixes)))}"
                        if fixes else ""))
        out.append(DrillProposal(f"DRILL-{s.service}", s.service, s.plan, ENVIRONMENT, f"{s.service} · {ENVIRONMENT} replica",
                                 plan["scenario"], window, stop, abort, list(MEASURES), steps, sorted(fixes), s.owner,
                                 reason, [eid] + [e for e in s.evidence if e != rule] + [rule]))
    return out, blocked
