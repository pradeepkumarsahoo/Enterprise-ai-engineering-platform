# Author: Pradeep Sahoo
"""Data quality, upstream tracing and follow-up (use case 9). Every status, cause and confidence is decided here.

Checks, per pipeline, on its latest run (a check that needs today's data is not evaluated when there
is no successful run today; freshness covers that case):
    freshness     daily: a successful run today once the due time has passed; hourly or stream: last
                  success no older than max_age_min
    volume        today's rows within volume_change_max_pct of the median of the row-count history
    completeness  every expected partition (e.g. region) present
    nulls         null rate of a column at or below its limit
    schema        columns exactly as expected
Status: failed (the run failed or was skipped, or a volume or completeness check fails) > late
(freshness) > failing (nulls or schema) > healthy.

Tracing, for each pipeline that is not healthy, walks its lineage upstream (pipelines and source
systems). A candidate cause is an upstream node (or the pipeline itself) with a failed run, a change
record in the last change_lookback_hours that touches it (the node, its credential, or the source
system), or both. Confidence is the sum of points, capped at 0.95:
    root_failed     0.30   the candidate node's run failed or was skipped today
    change_on_root  0.20   a change in the window touched the node, its credential or the source
    error_matches   0.10   the run's error is the kind the change would cause (e.g. credentials rejected
                           after a credential rotation)
    size_matches    0.18   the node's share of the source (e.g. its region) is within 5 points of the drop
    column_matches  0.30   the change names the column whose check fails
The lead cause needs lead_confidence_min; below that the cause is "not established". The model only
explains; it cannot change a status, a cause or a confidence.
"""
from __future__ import annotations

import hashlib
import json
import statistics
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

from ecc_core.evidence import Evidence
from ecc_core.safety import clean

from .sources import PipelineData, ts

VOLUME_CHANGE_MAX_PCT = 20.0
CHANGE_LOOKBACK_HOURS = 24
LEAD_CONFIDENCE_MIN = 0.5

POINTS = {"root_failed": 0.30, "change_on_root": 0.20, "error_matches": 0.10, "size_matches": 0.18,
          "column_matches": 0.30}
POINT_TEXT = {"root_failed": "its run failed or was skipped today", "change_on_root": "a recent change touched it",
              "error_matches": "the error matches the change", "size_matches": "its share of rows matches the drop",
              "column_matches": "the change names the failing column"}
MAX_CONFIDENCE = 0.95
SIZE_TOLERANCE_PTS = 5.0
ERROR_WORDS = {"credential_rotation": ("credential", "authentication", "permission denied"),
               "deploy": ("schema", "column"), "config": ("config",)}
DATA_PLATFORM = "Data platform"   # governance: who approves notices to report owners
STATUS_RANK = {"failed": 0, "late": 1, "failing": 2, "healthy": 3}
MARK = {"failed": "data incomplete", "late": "data late", "failing": "data quality issue"}
RUN_FAILED = ("failed", "skipped")


def band(conf: float) -> str:
    return "high" if conf >= 0.8 else "medium-high" if conf >= 0.6 else "medium" if conf >= 0.4 else "low"


@dataclass(frozen=True)
class Limits:
    """Set in [use_cases.pipelines.settings] of the product configuration; defaults above."""
    volume_change_max_pct: float = VOLUME_CHANGE_MAX_PCT
    change_lookback_hours: int = CHANGE_LOOKBACK_HOURS
    lead_confidence_min: float = LEAD_CONFIDENCE_MIN


@dataclass
class CheckResult:
    id: str
    pipeline: str
    kind: str
    passed: bool | None              # None: not evaluated (no successful run today, or not yet due)
    detail: str
    value: float | None = None       # volume: change in %; nulls: rate


@dataclass
class PipelineHealth:
    pipeline: str
    owner: str
    kind: str
    due: str
    status: str                      # failed | late | failing | healthy
    failing: list[str]               # check IDs
    detail: str                      # the first failing check, as shown
    latest_run: str                  # e.g. "skipped at 02:10: ..."
    feeds: list[str]                 # report IDs fed directly
    downstream: int                  # pipelines that read this one
    upstream: list[str]              # pipelines and source systems it reads
    evidence: list[str]


@dataclass
class Candidate:
    root: str
    change: str | None
    confidence: float
    band: str
    points: list[list]               # [rule, points]
    summary: str
    evidence: list[str]


@dataclass
class Trace:
    pipeline: str
    lead: Candidate | None
    others: list[Candidate]
    path: list[str]                  # source system ... root ... pipeline
    unrelated_changes: list[str]     # changes in the window that do not touch the lineage
    evidence: list[str]


@dataclass
class ReportImpact:
    report: str
    name: str
    owner: str
    due: str
    pipelines: list[str]
    mark: str
    evidence: list[str]


@dataclass
class Rerun:
    id: str
    pipeline: str
    order: int
    depends_on: str | None
    precondition: str
    approver_team: str
    reason: str
    evidence: list[str]


@dataclass
class Notice:
    id: str
    report: str
    to_team: str
    mark: str
    subject: str
    cause: str
    until: str
    approver_team: str
    evidence: list[str]


@dataclass
class Assessment:
    check_id: str
    as_of: str
    pipelines: list[PipelineHealth]  # not healthy first, then the healthy ones
    failing_checks: list[CheckResult]
    traces: list[Trace]
    reports: list[ReportImpact]
    reruns: list[Rerun]
    notices: list[Notice]
    unknowns: list[str]
    kpis: dict
    evidence: list[Evidence] = field(default_factory=list)


class _Book:
    def __init__(self):
        self.items: list[Evidence] = []

    def add(self, kind: str, source: str, summary: str) -> str:
        text, flags = clean(summary)
        eid = f"D{len(self.items) + 1}"
        self.items.append(Evidence(eid, kind, source, text, flags))
        return eid


def _hm(t: str | None) -> str:
    return ts(t).strftime("%H:%M") if t else "—"


def _age(minutes: float) -> str:
    h, m = divmod(int(minutes), 60)
    return f"{h} h {m} min" if h else f"{m} min"


def _pct(rate: float) -> str:
    return f"{rate * 100:g}%"


def _due(sched: dict) -> str:
    return sched["due"] if sched["type"] == "daily" else "hourly" if sched["type"] == "hourly" else f"{sched['max_age_min']} min"


def run_checks(name: str, spec: dict, runs: list, history: list, as_of: datetime, lim: Limits) -> list[CheckResult]:
    today = [r for r in runs if ts(r["started"]).date() == as_of.date()]
    ok = [r for r in today if r["status"] == "success"]
    last = ok[-1] if ok else None
    out = []
    sched = spec["schedule"]
    for c in spec["checks"]:
        k = c["kind"]
        if k == "freshness":
            if sched["type"] == "daily":
                due = datetime.combine(as_of.date(), datetime.strptime(sched["due"], "%H:%M").time(), as_of.tzinfo)
                if last and ts(last["finished"]) <= due:
                    out.append(CheckResult(c["id"], name, k, True, f"finished {_hm(last['finished'])}, due {sched['due']}"))
                elif as_of < due:
                    out.append(CheckResult(c["id"], name, k, None, f"due at {sched['due']}"))
                else:
                    out.append(CheckResult(c["id"], name, k, False,
                                           f"no successful run by {sched['due']}" if not last else
                                           f"finished {_hm(last['finished'])}, after the {sched['due']} deadline"))
            else:
                prior = [r for r in runs if r["status"] == "success"]
                age = (as_of - ts(prior[-1]["finished"])).total_seconds() / 60 if prior else None
                if age is not None and age <= sched["max_age_min"]:
                    out.append(CheckResult(c["id"], name, k, True, f"last success {_age(age)} ago"))
                else:
                    out.append(CheckResult(c["id"], name, k, False,
                                           f"last success {_age(age)} ago (limit {sched['max_age_min']} min)"
                                           if age is not None else "no successful run on record", age))
            continue
        if last is None:
            out.append(CheckResult(c["id"], name, k, None, "not evaluated: no successful run today"))
            continue
        if k == "volume":
            median = statistics.median(history)
            change = round((last["rows"] - median) / median * 100, 1)
            passed = abs(change) <= lim.volume_change_max_pct
            text = f"row count {'−' if change < 0 else '+'}{abs(change):.0f}% vs {len(history)}-day median"
            out.append(CheckResult(c["id"], name, k, passed,
                                   text if passed else f"{text} ({last['rows']:,} against {median:,.0f}; limit "
                                                       f"±{lim.volume_change_max_pct:g}%)", change))
        elif k == "completeness":
            got = last.get("partitions", {})
            missing = [p for p in c["expected"] if p not in got]
            out.append(CheckResult(c["id"], name, k, not missing,
                                   f"{c['column']} {', '.join(missing)} missing (has {', '.join(got)})" if missing
                                   else f"every {c['column']} present"))
        elif k == "nulls":
            rate = last.get("null_rates", {}).get(c["column"], 0.0)
            out.append(CheckResult(c["id"], name, k, rate <= c["limit"],
                                   f"null {c['column']} {_pct(rate)} (limit {_pct(c['limit'])})", rate))
        elif k == "schema":
            missing = [x for x in c["columns"] if x not in last["columns"]]
            extra = [x for x in last["columns"] if x not in c["columns"]]
            out.append(CheckResult(c["id"], name, k, not missing and not extra,
                                   "columns as expected" if not missing and not extra else
                                   f"columns differ: missing {', '.join(missing) or 'none'}, unexpected {', '.join(extra) or 'none'}"))
    return out


def _status(results: list[CheckResult], latest: dict | None) -> str:
    failed = {r.kind for r in results if r.passed is False}
    if (latest and latest["status"] in RUN_FAILED) or failed & {"volume", "completeness"}:
        return "failed"
    if "freshness" in failed:
        return "late"
    if failed & {"nulls", "schema"}:
        return "failing"
    return "healthy"


def _latest(runs: list) -> dict | None:
    return runs[-1] if runs else None


def _run_text(r: dict | None) -> str:
    if r is None:
        return "no run today"
    if r["status"] == "success":
        return f"succeeded {_hm(r['started'])}–{_hm(r['finished'])}, {r['rows']:,} rows"
    if r["status"] == "running":
        return f"still running since {_hm(r['started'])}"
    return f"{r['status']} at {_hm(r['started'])}" + (f": {r['error']}" if r.get("error") else "")


def assess(data: PipelineData, lim: Limits = Limits()) -> Assessment:
    ev = _Book()
    rule = ev.add("rule", "data quality policy",
                  f"Checks run in code on each pipeline's latest run: freshness against its schedule, row count within "
                  f"±{lim.volume_change_max_pct:g}% of the history median, expected partitions, null-rate limits and "
                  f"schema. Causes are traced upstream through lineage and change records from the last "
                  f"{lim.change_lookback_hours} hours; a cause below {lim.lead_confidence_min:g} confidence is not "
                  f"established, and no cause is ever above {MAX_CONFIDENCE:g}")
    downstream: dict[str, list[str]] = {}
    for name, spec in data.pipelines.items():
        for u in spec["upstream"]:
            downstream.setdefault(u, []).append(name)

    health: dict[str, PipelineHealth] = {}
    results: dict[str, list[CheckResult]] = {}
    failing: list[CheckResult] = []
    for name, spec in data.pipelines.items():
        runs = data.runs.get(name, [])
        res = run_checks(name, spec, runs, data.history.get(name, []), data.as_of, lim)
        results[name] = res
        status = _status(res, _latest(runs))
        bad = [r for r in res if r.passed is False]
        failing += bad
        eid = ""
        if status != "healthy":
            eid = ev.add("pipeline", "orchestrator run records + pipeline catalogue",
                         f"{name} ({spec['owner']}, {spec['kind']}, due {_due(spec['schedule'])}): latest run "
                         f"{_run_text(_latest(runs))}; failing: "
                         + ("; ".join(f"{r.id} {r.detail}" for r in bad) or "no check (the run itself did not complete)")
                         + f"; status {status}")
        health[name] = PipelineHealth(name, spec["owner"], spec["kind"], _due(spec["schedule"]), status,
                                      [r.id for r in bad], bad[0].detail if bad else "—", _run_text(_latest(runs)),
                                      list(spec.get("feeds", [])), len(downstream.get(name, [])), list(spec["upstream"]),
                                      [eid, rule] if eid else [rule])
    n_checks = sum(len(r) for r in results.values())
    healthy = [h for h in health.values() if h.status == "healthy"]
    agg = ev.add("health", "computed in code",
                 f"{len(health)} pipelines with {n_checks} quality checks; {len(failing)} checks fail; "
                 f"{len(healthy)} pipelines pass every check")

    window_start = data.as_of - timedelta(hours=lim.change_lookback_hours)
    in_window = [c for c in data.changes if window_start <= ts(c["at"]) <= data.as_of]
    change_ev = {c["id"]: ev.add("change", "change records",
                                 f"{c['id']} at {c['at'][:16].replace('T', ' ')} UTC, {c['type'].replace('_', ' ')} on "
                                 f"{c['target']}: {c['summary']}"
                                 + (f" (touches {', '.join(c['touches'])})" if c.get("touches") else ""))
                 for c in in_window}

    bad_pipes = sorted((h for h in health.values() if h.status != "healthy"),
                       key=lambda h: (STATUS_RANK[h.status], not h.feeds, h.pipeline))
    traces = [_trace(h, data, health, results, in_window, change_ev, lim, ev, rule) for h in bad_pipes]
    by_trace = {t.pipeline: t for t in traces}

    reports = _reports(bad_pipes, data, downstream, ev)
    reruns = _reruns(traces, data, health, downstream, ev)
    notices = _notices(reports, by_trace, reruns, data, ev)

    unknowns: list[str] = []
    for t in traces:
        h = health[t.pipeline]
        if t.lead is None:
            spec = data.pipelines[t.pipeline]
            unknowns.append(f"Why {t.pipeline} is {h.status}: its latest run is {h.latest_run}, no upstream run failed, and no "
                            f"change in the last {lim.change_lookback_hours} hours touched its lineage or its credential "
                            f"({spec['credential']})"
                            + (f"; {', '.join(t.unrelated_changes)} in the window touched other systems" if t.unrelated_changes
                               else "") + ".")
        elif t.lead.root in data.sources:
            unknowns.append(f"Whether {t.lead.change} explains all of {t.pipeline}'s failure: the change is on the source "
                            f"system {t.lead.root}, whose own data this check cannot see.")
    for r in reports:
        if r.mark == "data quality issue":
            unknowns.append(f"How many rows of {r.name} are wrong: the null-rate check counts empty values, not "
                            f"wrong ones.")

    late_or_failed = [h for h in bad_pipes if h.status in ("failed", "late")]
    kpis = {"pipelines": len(health), "checks": n_checks, "failing_checks": len(failing),
            "late_or_failed": len(late_or_failed), "feed_report": sum(bool(h.feeds) for h in late_or_failed),
            "failing_pipelines": sum(h.status == "failing" for h in bad_pipes), "healthy": len(healthy),
            "traced": sum(t.lead is not None for t in traces), "not_established": sum(t.lead is None for t in traces),
            "reports_affected": len(reports), "reruns": len(reruns), "notices": len(notices),
            "change_lookback_hours": lim.change_lookback_hours}
    summary = ev.add("check", "computed in code",
                     f"{kpis['late_or_failed']} pipelines late or failed and {kpis['failing_pipelines']} failing a check; "
                     f"{kpis['failing_checks']} of {kpis['checks']} checks fail; cause traced for {kpis['traced']} of "
                     f"{len(traces)}, not established for {kpis['not_established']}; {kpis['reports_affected']} reports "
                     f"affected; {kpis['reruns']} reruns and {kpis['notices']} notices proposed")
    for n in notices:
        n.evidence.append(summary)
    pipelines = bad_pipes + sorted(healthy, key=lambda h: h.pipeline)
    body = json.dumps({"pipelines": [asdict(h) for h in bad_pipes], "traces": [asdict(t) for t in traces],
                       "reruns": [asdict(r) for r in reruns], "notices": [asdict(n) for n in notices]}, sort_keys=True)
    check_id = "DPC-" + hashlib.sha256(body.encode()).hexdigest()[:10]
    return Assessment(check_id, data.as_of.isoformat().replace("+00:00", "Z"), pipelines, failing, traces, reports,
                      reruns, notices, unknowns, kpis, ev.items)


def _upstream(name: str, data: PipelineData) -> dict[str, str | None]:
    """Every node upstream of name (and name itself) -> the node one step closer to name."""
    seen: dict[str, str | None] = {name: None}
    queue = [name]
    while queue:
        n = queue.pop(0)
        for u in data.pipelines.get(n, {}).get("upstream", []):
            if u not in seen:
                seen[u] = n
                queue.append(u)
    return seen


def _touches(change: dict, node: str, data: PipelineData) -> bool:
    spec = data.pipelines.get(node)
    return change["target"] == node or (spec is not None and change["target"] == spec.get("credential"))


def _trace(h: PipelineHealth, data: PipelineData, health: dict, results: dict, in_window: list, change_ev: dict,
           lim: Limits, ev: _Book, rule: str) -> Trace:
    lineage = _upstream(h.pipeline, data)
    vol = next((r for r in results[h.pipeline] if r.kind == "volume" and r.passed is False), None)
    cols = {c["column"] for c in data.pipelines[h.pipeline]["checks"]
            if c.get("column") and f"{c['id']}" in h.failing and c["kind"] in ("nulls", "schema")}
    pairs: dict[tuple[str, str | None], None] = {}
    for node in lineage:
        latest = _latest(data.runs.get(node, [])) if node in data.pipelines else None
        matching = [c for c in in_window if _touches(c, node, data)]
        for c in matching:
            pairs[(node, c["id"])] = None
        if latest and latest["status"] in RUN_FAILED and not matching:
            pairs[(node, None)] = None
    changes = {c["id"]: c for c in in_window}
    cands: list[Candidate] = []
    for node, cid in pairs:
        c = changes.get(cid) if cid else None
        latest = _latest(data.runs.get(node, [])) if node in data.pipelines else None
        pts: list[list] = []
        if latest and latest["status"] in RUN_FAILED:
            pts.append(["root_failed", POINTS["root_failed"]])
        if c:
            pts.append(["change_on_root", POINTS["change_on_root"]])
            err = (latest or {}).get("error", "").lower()
            if err and any(w in err for w in ERROR_WORDS.get(c["type"], ())):
                pts.append(["error_matches", POINTS["error_matches"]])
            if cols & set(c.get("touches", [])):
                pts.append(["column_matches", POINTS["column_matches"]])
        region = data.pipelines.get(node, {}).get("region")
        if vol and region:
            share = next((data.sources[s]["region_share"][region] for s in data.pipelines[node]["upstream"]
                          if region in data.sources.get(s, {}).get("region_share", {})), None)
            if share is not None and abs(-vol.value - share * 100) <= SIZE_TOLERANCE_PTS:
                pts.append(["size_matches", POINTS["size_matches"]])
        conf = round(min(sum(p for _, p in pts), MAX_CONFIDENCE), 2)
        what = (f"{node} {_run_text(latest)}" if latest and latest["status"] in RUN_FAILED else
                f"{node} ({'source system' if node in data.sources else 'pipeline'})")
        summary = (what + (f"; {c['id']} ({c['type'].replace('_', ' ')} on {c['target']}) at "
                           f"{c['at'][11:16]} UTC" if c else "")
                   + (f"; {region} is {round(share * 100):g}% of rows against a {-vol.value:.0f}% drop"
                      if any(p[0] == "size_matches" for p in pts) else ""))
        eid = ev.add("candidate", "lineage + run records + change records",
                     f"Candidate cause of {h.pipeline}: {summary}. Points: "
                     + ", ".join(f"{POINT_TEXT[k]} +{v:g}" for k, v in pts) + f" = {conf:g} ({band(conf)})")
        cands.append(Candidate(node, cid, conf, band(conf), pts, summary,
                               [eid] + ([change_ev[cid]] if cid else []) + [e for e in health[node].evidence if e != rule]
                               if node in health else [eid] + ([change_ev[cid]] if cid else [])))
    cands.sort(key=lambda x: (-x.confidence, x.root))
    lead = cands[0] if cands and cands[0].confidence >= lim.lead_confidence_min else None
    unrelated = [f"{c['id']} ({c['target']})" for c in in_window
                 if not any(_touches(c, n, data) for n in lineage)]
    root = lead.root if lead else h.pipeline
    path, n = [], root
    while n is not None:
        path.append(n)
        n = lineage.get(n)
    if root in data.pipelines:
        src = next((u for u in data.pipelines[root]["upstream"] if u in data.sources), None)
        if src:
            path.insert(0, src)
    return Trace(h.pipeline, lead, cands[1:] if lead else cands, path, unrelated,
                 [e for c in cands for e in c.evidence[:1]] + h.evidence)


def _reports(bad: list[PipelineHealth], data: PipelineData, downstream: dict, ev: _Book) -> list[ReportImpact]:
    hits: dict[str, list[str]] = {}
    for h in bad:
        queue, seen = [h.pipeline], {h.pipeline}
        while queue:
            n = queue.pop(0)
            for rep in data.pipelines[n].get("feeds", []):
                if h.pipeline not in hits.setdefault(rep, []):
                    hits[rep].append(h.pipeline)
            for d in downstream.get(n, []):
                if d not in seen:
                    seen.add(d)
                    queue.append(d)
    status = {h.pipeline: h for h in bad}
    out = []
    for rep in sorted(hits):
        r = data.reports[rep]
        worst = min((status[p].status for p in hits[rep]), key=STATUS_RANK.get)
        eid = ev.add("report", "lineage graph",
                     f"{r['name']} ({r['owner']}, due {r['due']}) reads {', '.join(hits[rep])}; marked "
                     f"“{MARK[worst]}” until fixed")
        out.append(ReportImpact(rep, r["name"], r["owner"], r["due"], hits[rep], MARK[worst],
                                [eid] + [e for p in hits[rep] for e in status[p].evidence[:1]]))
    return out


def _reruns(traces: list[Trace], data: PipelineData, health: dict, downstream: dict, ev: _Book) -> list[Rerun]:
    out: list[Rerun] = []
    groups: dict[str, list[Trace]] = {}
    for t in traces:
        if t.lead and t.lead.root in data.pipelines and any(p[0] == "root_failed" for p in t.lead.points):
            groups.setdefault(t.lead.root, []).append(t)
    for root, ts_ in groups.items():
        lead = next(t.lead for t in ts_)
        order = _order(root, {t.pipeline for t in ts_} | {root}, downstream)
        prev = None
        change = next((c for c in data.changes if c["id"] == lead.change), None)
        for n in order:
            if n == root:
                pre = (f"{root}'s credential {data.pipelines[root]['credential']} holds the secret rotated by {change['id']}"
                       if change and change["type"] == "credential_rotation" else
                       f"the cause found for {root} is fixed")
            else:
                pre = f"{prev} succeeded"
            eid = ev.add("rerun", "computed in code",
                         f"RERUN-{n}: rerun {n} ({health[n].owner}) once {pre}; step {len(out) + 1} in lineage order")
            out.append(Rerun(f"RERUN-{n}", n, len(out) + 1, prev, pre, health[n].owner,
                             f"{health[n].status}; likely cause {lead.root}" + (f" after {lead.change}" if lead.change else ""),
                             [eid] + lead.evidence[:2]))
            prev = f"RERUN-{n}"
    return out


def _order(root: str, members: set[str], downstream: dict) -> list[str]:
    out, queue, seen = [], [root], {root}
    while queue:
        n = queue.pop(0)
        if n in members:
            out.append(n)
        for d in sorted(downstream.get(n, [])):
            if d not in seen:
                seen.add(d)
                queue.append(d)
    return out


def _notices(reports: list[ReportImpact], traces: dict, reruns: list[Rerun], data: PipelineData,
             ev: _Book) -> list[Notice]:
    out = []
    rerun_of = {r.pipeline: r.id for r in reruns}
    order = {r.id: r.order for r in reruns}
    for r in reports:
        best: dict[tuple, tuple] = {}
        causes, until, ids = [], [], []
        for p in r.pipelines:
            t = traces[p]
            if t.lead:
                k = (t.lead.root, t.lead.change)
                if k not in best or t.lead.confidence > best[k][1].confidence:
                    best[k] = (p, t.lead)
                if p in rerun_of:
                    ids.append(rerun_of[p])
                else:
                    until.append(f"{t.lead.root} is fixed and {p} runs again")
            else:
                causes.append(f"{p}: cause not established")
                until.append(f"the cause of {p} is found")
        causes = [f"{p}: likely {c.root}" + (f" after {c.change}" if c.change else "") + f" ({c.band}, {c.confidence:g})"
                  for p, c in best.values()] + causes
        if ids:
            ids.sort(key=order.get)
            until.insert(0, (" and ".join(ids)) + (" succeed" if len(ids) > 1 else " succeeds"))
        eid = ev.add("notice", "computed in code",
                     f"NOTICE-{r.report}: to {r.owner} about {r.name}, marked “{r.mark}”; " + "; ".join(causes)
                     + f"; until {' and '.join(dict.fromkeys(until))}; approved by {DATA_PLATFORM} before it is sent")
        out.append(Notice(f"NOTICE-{r.report}", r.report, r.owner, r.mark,
                          f"{r.name}: {r.mark} today", "; ".join(causes), " and ".join(dict.fromkeys(until)),
                          DATA_PLATFORM, [eid] + r.evidence))
    return out
