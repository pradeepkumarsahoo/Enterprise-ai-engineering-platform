# Author: Pradeep Sahoo
"""Breaking-change check for event and API contracts (use case 8). Every rule, impact and notice is decided here.

Field rules, comparing the published schema with the proposed one (a field is keyed by name, and for
an API also by request or response):
    renamed          a field disappears and a new one names it in renamed_from      breaking · silent
    removed          a field consumers read disappears                              breaking · silent
    type_changed     same field, different type                                     breaking · error
    number_changed   same protobuf field, different field number                    breaking · silent
    required_added   a new required request field                                   breaking · error (every caller)
    made_required    an optional request field becomes required                     breaking · error (every caller)
    added_optional   a new optional field, or any new response or event field       not breaking
    request_removed  a request field disappears (the producer ignores it)           not breaking
"Silent" means an old reader gets a default value or a missing field, with no error.

Consumers of a changed contract are the declared ones (service catalogue) plus the observed ones (traces
in the last trace_window_days). Impact of a breaking change on each consumer:
    unknown           no traces in the window, so what it reads is not established
    safe              it reads none of the affected fields (and no request-side rule applies)
    test_fails        it is hit, and a CI contract test asserts on a field it is hit by: caught before release
    breaks_silently   it is hit, no test covers it, and the failure is silent
    breaks_with_error it is hit, no test covers it, and the failure raises an error
Findings: a consumer seen in traces but not declared, a catalogue that disagrees with CI about
contract tests, and a consumer with no owner in the catalogue. The migration plan (expand, migrate,
contract) and the notices are set up here; the model only explains and words them.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from ecc_core.evidence import Evidence
from ecc_core.safety import clean

from .sources import ContractData

TRACE_WINDOW_DAYS = 7
RETIRE_AFTER_DAYS = 30

IMPACT_RANK = {"breaks_silently": 0, "breaks_with_error": 1, "unknown": 2, "test_fails": 3, "safe": 4}
IMPACT_TEXT = {"breaks_silently": "breaks silently", "breaks_with_error": "breaks with an error",
               "unknown": "unknown usage", "test_fails": "contract test fails", "safe": "safe"}
NOTIFY = ("breaks_silently", "breaks_with_error", "unknown", "test_fails")
_NUMERIC = ("int32", "int64", "uint32", "uint64", "float", "double", "integer", "number")


@dataclass(frozen=True)
class Limits:
    """Set in [use_cases.contracts.settings] of the product configuration; defaults above."""
    trace_window_days: int = TRACE_WINDOW_DAYS
    retire_after_days: int = RETIRE_AFTER_DAYS


@dataclass
class FieldChange:
    field: str
    kind: str                        # see the module docstring
    breaking: bool
    failure: str                     # silent | error | "" (not breaking)
    side: str                        # read: hits readers of the field · request: hits every caller
    detail: str
    new_name: str = ""
    action: str = ""                 # what a consumer must do, "" when nothing
    evidence: list[str] = field(default_factory=list)


@dataclass
class ConsumerImpact:
    consumer: str
    owner: str | None                # from the service catalogue; None: not in the catalogue
    declared: bool                   # listed as a consumer in the service catalogue
    catalogue_tests: bool | None     # what the catalogue says; None when not declared
    tests: list[str]                 # CI contract test IDs for this consumer and contract
    test_fields: list[str]
    observed: bool                   # traces in the window
    count: int | None
    version_read: str | None
    fields_read: list[str]
    hit_fields: list[str]            # affected fields it reads
    impact: str
    reason: str
    evidence: list[str]


@dataclass
class ContractChange:
    id: str
    contract: str
    kind: str                        # event | api
    format: str                      # protobuf | openapi
    file: str
    producer: str
    producer_team: str | None
    from_version: str
    to_version: str
    release: str
    change: str                      # change record, "" when none yet
    pr: str
    title: str
    classification: str              # breaking | non_breaking
    headline: str                    # e.g. "renames pts to points"
    old_fields: list[dict]
    new_fields: list[dict]
    field_changes: list[FieldChange]
    consumers: list[ConsumerImpact]
    evidence: list[str]


@dataclass
class Finding:
    kind: str                        # undeclared_consumer | catalogue_drift | no_owner
    contract: str
    consumer: str
    detail: str
    evidence: list[str]


@dataclass
class PlanStep:
    n: int
    text: str
    owner: str
    evidence: list[str]


@dataclass
class Notice:
    id: str
    change: str
    contract: str
    consumer: str
    to_team: str
    impact: str
    subject: str
    action: str
    approver_team: str
    evidence: list[str]


@dataclass
class Assessment:
    check_id: str
    as_of: str
    changes: list[ContractChange]
    findings: list[Finding]
    plans: dict                      # change id -> list[PlanStep]
    notices: list[Notice]
    blocked: list[str]               # consumers that need a notice but have no owner
    unknowns: list[str]
    kpis: dict
    evidence: list[Evidence] = field(default_factory=list)


class _Book:
    def __init__(self):
        self.items: list[Evidence] = []

    def add(self, kind: str, source: str, summary: str) -> str:
        text, flags = clean(summary)
        eid = f"P{len(self.items) + 1}"
        self.items.append(Evidence(eid, kind, source, text, flags))
        return eid


def _key(f: dict) -> tuple[str, str]:
    return f["name"], f.get("in", "")


def _label(f: dict, fmt: str) -> str:
    if fmt == "protobuf":
        return f"{f['name']} (field {f['number']})"
    return f"{f['name']} ({f['in']})"


def _default(type_: str) -> str:
    return "the default value, 0," if type_ in _NUMERIC else "an empty value"


def diff_fields(old: list[dict], new: list[dict], fmt: str) -> list[FieldChange]:
    """Field-level rules. Order: changes to existing fields in schema order, then new fields."""
    oldm = {_key(f): f for f in old}
    newm = {_key(f): f for f in new}
    renamed = {(f["renamed_from"], f.get("in", "")): f for f in new if f.get("renamed_from")}
    out: list[FieldChange] = []
    for k, f in oldm.items():
        request = f.get("in") == "request"
        side = "request" if request else "read"
        if k in newm:
            g = newm[k]
            if g["type"] != f["type"]:
                out.append(FieldChange(f["name"], "type_changed", True, "error", side,
                                       f"{_label(f, fmt)} changes type from {f['type']} to {g['type']}; "
                                       + ("callers that send the old type are rejected" if request
                                          else "readers that parse the old type fail with an error"),
                                       action=f"{'send' if request else 'read'} {f['name']} as {g['type']}"))
            if fmt == "protobuf" and g["number"] != f["number"]:
                out.append(FieldChange(f["name"], "number_changed", True, "silent", side,
                                       f"{f['name']} moves from field {f['number']} to field {g['number']}; readers "
                                       f"built from the old schema get {_default(f['type'])} with no error",
                                       action=f"regenerate code from the new schema for {f['name']}"))
            if request and g.get("required") and not f.get("required"):
                out.append(FieldChange(f["name"], "made_required", True, "error", "request",
                                       f"{_label(f, fmt)} becomes required; callers that do not send it are rejected",
                                       action=f"send {f['name']} on every request"))
        elif k in renamed:
            g = renamed[k]
            if request:
                out.append(FieldChange(f["name"], "renamed", True, "error", "request",
                                       f"request field {f['name']} is renamed to {g['name']}; callers that send "
                                       f"{f['name']} are rejected", g["name"], f"send {g['name']} instead of {f['name']}"))
            else:
                out.append(FieldChange(f["name"], "renamed", True, "silent", "read",
                                       f"{_label(f, fmt)} is renamed to {_label(g, fmt)}; readers of {f['name']} get "
                                       f"{_default(f['type'])} with no error", g["name"],
                                       f"read {g['name']} instead of {f['name']}"))
        elif request:
            out.append(FieldChange(f["name"], "request_removed", False, "", "request",
                                   f"request field {f['name']} is removed; the producer ignores it if sent"))
        else:
            out.append(FieldChange(f["name"], "removed", True, "silent", "read",
                                   f"{_label(f, fmt)} is removed; readers of {f['name']} get {_default(f['type'])} "
                                   f"with no error", action=f"stop reading {f['name']}"))
    for k, g in newm.items():
        if k in oldm or g.get("renamed_from"):
            continue
        if g.get("in") == "request" and g.get("required"):
            out.append(FieldChange(g["name"], "required_added", True, "error", "request",
                                   f"new required request field {g['name']}; callers that do not send it are rejected",
                                   action=f"send {g['name']} on every request"))
        else:
            out.append(FieldChange(g["name"], "added_optional", False, "", "read",
                                   f"new optional field {_label(g, fmt)}; old readers ignore it"))
    return out


def _headline(fcs: list[FieldChange]) -> str:
    parts = []
    for fc in fcs:
        if not fc.breaking:
            continue
        parts.append({"renamed": f"renames {fc.field} to {fc.new_name}", "removed": f"removes {fc.field}",
                      "type_changed": f"changes the type of {fc.field}", "number_changed": f"moves {fc.field}",
                      "required_added": f"adds required {fc.field}",
                      "made_required": f"makes {fc.field} required"}[fc.kind])
    return ", ".join(dict.fromkeys(parts)) or "adds optional fields only"


def assess(data: ContractData, lim: Limits = Limits()) -> Assessment:
    ev = _Book()
    rule = ev.add("rule", "contract policy",
                  f"A change is breaking when it removes, renames or retypes a field consumers read, moves a protobuf "
                  f"field number, or adds or tightens a required request field. Consumers come from the service "
                  f"catalogue and the last {lim.trace_window_days} days of traces. An old version stays published "
                  f"alongside the new one and is retired no earlier than {lim.retire_after_days} days later, and only "
                  f"when traces show zero reads of it")
    services = data.catalogue.get("services", {})
    declared_all = data.catalogue.get("contracts", {})
    start = data.as_of - timedelta(days=lim.trace_window_days)
    in_window = [r for r in data.reads if start <= date.fromisoformat(r["last_seen"]) < data.as_of]

    tested = {t["contract"] for t in data.tests}
    n_events = sum(c["kind"] == "event" for c in data.registry.values())
    pct = round(100 * len(tested & set(data.registry)) / len(data.registry)) if data.registry else 0
    reg = ev.add("registry", "schema registry + API specs + CI test registry",
                 f"{len(data.registry)} published contracts ({n_events} events, {len(data.registry) - n_events} APIs); "
                 f"{len(tested & set(data.registry))} have at least one consumer contract test in CI ({pct}%)")

    changes: list[ContractChange] = []
    findings: list[Finding] = []
    unknowns: list[str] = []
    owners_missing: dict[str, str] = {}
    for c in data.changes:
        spec = data.registry.get(c["contract"])
        if spec is None:
            raise ValueError(f"{c['id']} changes {c['contract']}, which is not in the schema registry")
        if spec["version"] != c["from_version"]:
            raise ValueError(f"{c['id']} is based on {c['contract']} {c['from_version']}, but the registry has "
                             f"{spec['version']}; the proposed schema must be diffed against the published one")
        fcs = diff_fields(spec["fields"], c["fields"], spec["format"])
        breaking = any(f.breaking for f in fcs)
        team = services.get(spec["producer"], {}).get("owner")
        headline = _headline(fcs)
        for fc in fcs:
            fc.evidence.append(ev.add("field_change", "schema registry + pull request",
                                      f"{c['contract']} {c['from_version']} → {c['to_version']}: {fc.detail}"
                                      + (f" (breaking, {fc.failure})" if fc.breaking else " (not breaking)")))
        declared = declared_all.get(c["contract"], {}).get("consumers", {})
        observed: dict[str, dict] = {}
        for r in sorted(in_window, key=lambda r: r["last_seen"]):
            if r["contract"] == c["contract"]:
                o = observed.setdefault(r["consumer"], {"count": 0, "fields": [], "version": r["version"]})
                o["count"] += r["count"]
                o["fields"] = list(dict.fromkeys(o["fields"] + r["fields"]))
                o["version"] = r["version"]
        hit_read = {fc.field for fc in fcs if fc.breaking and fc.side == "read"}
        hit_request = [fc for fc in fcs if fc.breaking and fc.side == "request"]
        consumers: list[ConsumerImpact] = []
        for name in sorted(set(declared) | set(observed)):
            owner = services.get(name, {}).get("owner")
            mine = [t for t in data.tests if t["consumer"] == name and t["contract"] == c["contract"]]
            t_fields = list(dict.fromkeys(f for t in mine for f in t["fields"]))
            o = observed.get(name)
            hit = sorted(hit_read & set(o["fields"])) if o else []
            if not breaking:
                impact, reason = "safe", "the change is not breaking"
            elif o is None:
                impact, reason = "unknown", f"no traces in the last {lim.trace_window_days} days"
            elif not hit and not hit_request:
                impact, reason = "safe", "reads none of the affected fields"
            else:
                covering = [t["id"] for t in mine if hit_request or set(t["fields"]) & set(hit)]
                relevant = hit_request + [fc for fc in fcs if fc.breaking and fc.field in hit]
                if covering:
                    impact, reason = "test_fails", f"contract test {', '.join(covering)} asserts on " + (
                        ", ".join(hit) if hit else "the request") + " and fails in CI"
                elif any(fc.failure == "error" for fc in relevant):
                    impact, reason = "breaks_with_error", "no contract test covers it; the failure raises an error"
                else:
                    impact, reason = "breaks_silently", "no contract test covers it; the failure is silent"
            d = declared.get(name)
            eid = ev.add("consumer", "service catalogue + traces + CI test registry",
                         f"{name} ({owner or 'no owner in the catalogue'}) on {c['contract']}: "
                         + (f"declared in the catalogue (contract tests: {'yes' if d.get('contract_tests') else 'no'})"
                            if d is not None else "not declared in the catalogue")
                         + (f"; traces: {o['count']:,} {c['contract']} {o['version']} "
                            f"{'messages' if spec['kind'] == 'event' else 'calls'} in the last {lim.trace_window_days} "
                            f"days, reads {', '.join(o['fields'])}" if o else
                            f"; no traces in the last {lim.trace_window_days} days")
                         + (f"; CI contract test {', '.join(t['id'] for t in mine)} asserts on {', '.join(t_fields)}"
                            if mine else "; no contract test in CI")
                         + (f". Impact: {IMPACT_TEXT[impact]} ({reason})" if breaking else ""))
            consumers.append(ConsumerImpact(name, owner, d is not None,
                                            bool(d.get("contract_tests")) if d is not None else None,
                                            [t["id"] for t in mine], t_fields, o is not None,
                                            o["count"] if o else None, o["version"] if o else None,
                                            o["fields"] if o else [], hit, impact, reason, [eid]))
            if d is None:
                findings.append(Finding("undeclared_consumer", c["contract"], name,
                                        f"{name} reads {c['contract']} in traces but is not a declared consumer in the "
                                        f"service catalogue", [eid]))
            elif bool(d.get("contract_tests")) != bool(mine):
                findings.append(Finding("catalogue_drift", c["contract"], name,
                                        f"the catalogue says {name} {'has' if d.get('contract_tests') else 'has no'} "
                                        f"contract tests for {c['contract']}; CI has "
                                        f"{'none' if not mine else ', '.join(t['id'] for t in mine)}", [eid]))
            if owner is None and name not in owners_missing:
                owners_missing[name] = eid
                findings.append(Finding("no_owner", c["contract"], name,
                                        f"{name} is not a service in the catalogue, so it has no owner to notify", [eid]))
        consumers.sort(key=lambda x: (IMPACT_RANK[x.impact], x.consumer))
        n_aff = sum(x.impact in NOTIFY for x in consumers)
        eid = ev.add("change", "pull request + schema registry",
                     f"{c['id']} {c['contract']} {c['from_version']} → {c['to_version']} ({spec['kind']}, {spec['format']}, "
                     f"producer {spec['producer']}, {team or 'no owner'}) in {c['release']}"
                     + (f", {c['change']}" if c.get("change") else "") + f", {c['pr']} “{c.get('title', '')}”: "
                     + f"{sum(f.breaking for f in fcs)} breaking and {sum(not f.breaking for f in fcs)} non-breaking "
                       f"field changes; {len(consumers)} consumers"
                     + (f", {n_aff} affected, {sum(x.impact == 'unknown' for x in consumers)} with unknown usage"
                        if breaking else ""))
        changes.append(ContractChange(c["id"], c["contract"], spec["kind"], spec["format"], spec.get("file", ""),
                                      spec["producer"], team, c["from_version"], c["to_version"], c["release"],
                                      c.get("change", ""), c["pr"], c.get("title", ""),
                                      "breaking" if breaking else "non_breaking", headline, spec["fields"], c["fields"],
                                      fcs, consumers, [eid] + [e for f in fcs for e in f.evidence] + [rule]))

    for ch in changes:
        for x in ch.consumers:
            if ch.classification == "breaking" and x.impact == "unknown":
                fields = ", ".join(sorted({fc.field for fc in ch.field_changes if fc.breaking}))
                unknowns.append(f"Whether {x.consumer} reads {fields} of {ch.contract}: it sent no traces in the last "
                                f"{lim.trace_window_days} days" + ("" if x.tests else " and has no contract test") + ".")
    for f in findings:
        if f.kind == "no_owner":
            unknowns.append(f"{f.consumer} is not a service in the catalogue, so no owner can be notified when a "
                            f"contract it reads changes.")
        elif f.kind == "undeclared_consumer":
            unknowns.append(f"{f.consumer} reads {f.contract} but is not declared in the service catalogue; a consumer "
                            f"that is neither declared nor seen in traces cannot be found.")

    plans, notices, blocked = _plan(changes, findings, lim, ev, rule)

    br = [ch for ch in changes if ch.classification == "breaking"]
    kpis = {"contracts": len(data.registry), "events": n_events, "apis": len(data.registry) - n_events,
            "tested_contracts": len(tested & set(data.registry)), "tested_pct": pct,
            "changes": len(changes), "breaking": len(br),
            "consumers": sum(len(ch.consumers) for ch in br),
            "affected": sum(x.impact in NOTIFY for ch in br for x in ch.consumers),
            "unknown_usage": sum(x.impact == "unknown" for ch in br for x in ch.consumers),
            "breaks_silently": sum(x.impact == "breaks_silently" for ch in br for x in ch.consumers),
            "undeclared": sum(f.kind == "undeclared_consumer" for f in findings),
            "catalogue_drift": sum(f.kind == "catalogue_drift" for f in findings),
            "notices": len(notices), "trace_window_days": lim.trace_window_days,
            "retire_after_days": lim.retire_after_days}
    summary = ev.add("check", "computed in code",
                     f"{kpis['changes']} proposed contract changes, {kpis['breaking']} breaking; the breaking changes have "
                     f"{kpis['consumers']} consumers, {kpis['affected']} affected ({kpis['breaks_silently']} breaking "
                     f"silently, {kpis['unknown_usage']} with unknown usage); {kpis['undeclared']} undeclared consumer; "
                     f"{kpis['catalogue_drift']} catalogue entry that disagrees with CI; {kpis['notices']} notices drafted")
    for n in notices:
        n.evidence.append(summary)
    for ch in changes:
        ch.evidence.insert(1, reg)
    body = json.dumps({"changes": [asdict(c) for c in changes], "notices": [asdict(n) for n in notices],
                       "plans": {k: [asdict(s) for s in v] for k, v in plans.items()}}, sort_keys=True)
    check_id = "APC-" + hashlib.sha256(body.encode()).hexdigest()[:10]
    return Assessment(check_id, str(data.as_of), changes, findings, plans, notices, blocked, unknowns, kpis, ev.items)


def consumer_action(ch: ContractChange, x: ConsumerImpact) -> str:
    """What one consumer must do for one breaking change, in code."""
    acts = [fc.action for fc in ch.field_changes if fc.breaking and (fc.side == "request" or fc.field in x.hit_fields)]
    if x.impact == "unknown":
        fields = ", ".join(sorted({fc.field for fc in ch.field_changes if fc.breaking}))
        return (f"confirm whether {x.consumer} uses {fields}; if it does, move it to {ch.to_version} and "
                + "; ".join(dict.fromkeys(fc.action for fc in ch.field_changes if fc.breaking)))
    return f"move {x.consumer} to {ch.to_version} and " + "; ".join(dict.fromkeys(acts)) + (
        ", and update contract test " + ", ".join(x.tests) if x.impact == "test_fails" else "")


def _plan(changes: list[ContractChange], findings: list[Finding], lim: Limits, ev: _Book,
          rule: str) -> tuple[dict, list[Notice], list[str]]:
    plans: dict[str, list[PlanStep]] = {}
    notices: list[Notice] = []
    blocked: list[str] = []
    for ch in (c for c in changes if c.classification == "breaking"):
        producer_team = ch.producer_team or "unassigned"
        steps: list[PlanStep] = []

        def step(text: str, owner: str, evid: list[str]) -> None:
            steps.append(PlanStep(len(steps) + 1, text[0].upper() + text[1:], owner, evid))

        verb = "writes" if ch.kind == "event" else "serves"
        step(f"publish {ch.contract} {ch.to_version} alongside {ch.from_version}; {ch.producer} {verb} both versions, "
             f"so {ch.release} ships without removing {ch.from_version}", producer_team, [ch.evidence[0], rule])
        hit = [x for x in ch.consumers if x.impact in NOTIFY]
        for x in hit:
            step(consumer_action(ch, x), x.owner or "unassigned", x.evidence)
        drift = {f.consumer for f in findings if f.kind == "catalogue_drift" and f.contract == ch.contract}
        for x in hit:
            if not x.tests:
                new_fields = sorted({fc.new_name or fc.field for fc in ch.field_changes if fc.breaking}
                                    if x.impact == "unknown" else
                                    {fc.new_name or fc.field for fc in ch.field_changes if fc.breaking and fc.field in x.hit_fields})
                step(f"add a consumer contract test for {x.consumer} on {ch.to_version} covering {', '.join(new_fields)}"
                     + (" (the catalogue says it has one; CI has none)" if x.consumer in drift else ""),
                     x.owner or "unassigned", x.evidence)
        for f in findings:
            if f.kind == "undeclared_consumer" and f.contract == ch.contract:
                x = next(x for x in ch.consumers if x.consumer == f.consumer)
                step(f"register {f.consumer} as a consumer of {ch.contract} in the service catalogue", x.owner or "unassigned",
                     f.evidence)
        step(f"retire {ch.from_version} no earlier than {lim.retire_after_days} days after {ch.to_version} is published, "
             f"and only when traces show zero {ch.from_version} reads and every step above is done", producer_team, [rule])
        plans[ch.id] = steps

        for x in hit:
            if x.owner is None:
                blocked.append(f"{x.consumer} ({ch.contract})")
                continue
            eid = ev.add("notice", "computed in code",
                         f"NOTICE-{ch.contract}-{x.consumer}: to {x.owner} about {ch.contract} {ch.to_version} in "
                         f"{ch.release}; impact {IMPACT_TEXT[x.impact]}; action: {consumer_action(ch, x)}; approved by "
                         f"{producer_team} before it is sent")
            notices.append(Notice(f"NOTICE-{ch.contract}-{x.consumer}", ch.id, ch.contract, x.consumer, x.owner, x.impact,
                                  f"{ch.contract} {ch.to_version} {ch.headline}: action needed by {x.consumer}",
                                  consumer_action(ch, x), producer_team,
                                  [eid] + x.evidence + [e for e in ch.evidence if e != rule][:3] + [rule]))
    return plans, notices, blocked
