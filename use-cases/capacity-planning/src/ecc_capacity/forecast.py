# Author: Pradeep Sahoo
"""Peak forecast, headroom and scaling proposals (use case 6). All numbers are computed here.

    baseline  = linear trend of weekly peaks, fitted on weeks without a promotion
    uplift    = 1 + (past event peak / baseline that week - 1) / past region share x new region share
    forecast  = baseline in the event week x uplift
    headroom  = (capacity - forecast) / capacity

Bands: short (headroom below 0), tight (below headroom_min), over-provisioned (above over_headroom_min
with CPU p95 under over_cpu_p95_max), ok, or unknown when the data cannot support a forecast. A
service is never shown as ok when its forecast could not be made.

Proposals size the scaling unit so headroom reaches headroom_target; over-provisioned services get a
rightsizing proposal to the same target. The model only explains these; it cannot change a number.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from ecc_core.evidence import Evidence
from ecc_core.safety import clean

from .sources import CapacityData

HEADROOM_MIN = 0.15
HEADROOM_TARGET = 0.25
OVER_HEADROOM_MIN = 0.60
OVER_CPU_P95_MAX = 25.0
MIN_WEEKS = 8


@dataclass(frozen=True)
class Limits:
    """Set in [use_cases.capacity.settings] of the product configuration; defaults above."""
    headroom_min: float = HEADROOM_MIN
    headroom_target: float = HEADROOM_TARGET
    over_headroom_min: float = OVER_HEADROOM_MIN
    over_cpu_p95_max: float = OVER_CPU_P95_MAX
    min_weeks: int = MIN_WEEKS
    event: str = ""                  # event id to plan for; "" = the next upcoming event


@dataclass
class ServiceForecast:
    service: str
    tier: int
    owner: str
    band: str                        # short | tight | ok | over_provisioned | unknown
    capacity_rps: int
    constraint: str
    baseline_rps: int
    past_peak_rps: int | None
    uplift: float | None
    forecast_rps: int | None
    headroom: float | None
    cpu_p95: float
    weeks_used: int
    evidence: list[str]
    unknown: str = ""


@dataclass
class Proposal:
    id: str
    service: str
    kind: str                        # scale_up | rightsize
    scaling_unit: str
    units_from: int
    units_to: int
    capacity_after_rps: int
    headroom_after: float
    monthly_cost_usd: int            # positive for scale-up, negative for rightsizing
    apply_by: str
    owner_team: str
    evidence: list[str]
    capped: bool = False             # the target needs more than max_units


@dataclass
class Plan:
    plan_id: str
    as_of: str
    event: dict
    past_event: dict | None
    services: list[ServiceForecast]
    proposals: list[Proposal]
    unknowns: list[str]
    first_constraint: str | None
    kpis: dict
    evidence: list[Evidence] = field(default_factory=list)


def week_start(key: str) -> date:
    """'2026-W41' -> Monday of that ISO week."""
    y, w = key.split("-W")
    return date.fromisocalendar(int(y), int(w), 1)


def week_key(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def fit(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Least-squares line through (x, y): returns (slope, intercept)."""
    n = len(points)
    mx = sum(x for x, _ in points) / n
    my = sum(y for _, y in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points)
    slope = sum((x - mx) * (y - my) for x, y in points) / sxx if sxx else 0.0
    return slope, my - slope * mx


def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


class _Book:
    def __init__(self):
        self.items: list[Evidence] = []

    def add(self, kind: str, source: str, summary: str) -> str:
        text, flags = clean(summary)
        eid = f"P{len(self.items) + 1}"
        self.items.append(Evidence(eid, kind, source, text, flags))
        return eid


def _events(data: CapacityData, lim: Limits) -> tuple[dict, dict | None]:
    events = sorted(data.promotions["events"], key=lambda e: e["start"])
    if lim.event:
        event = next((e for e in events if e["id"] == lim.event), None)
        if event is None:
            raise ValueError(f"No promotion {lim.event} in the calendar")
    else:
        event = next((e for e in events if date.fromisoformat(e["start"]) > data.as_of), None)
        if event is None:
            raise ValueError(f"No promotion after {data.as_of} in the calendar")
    past = [e for e in events if date.fromisoformat(e["end"]) < date.fromisoformat(event["start"])
            and date.fromisoformat(e["end"]) <= data.as_of]
    return event, (past[-1] if past else None)


def forecast(data: CapacityData, lim: Limits = Limits()) -> Plan:
    ev = _Book()
    event, past = _events(data, lim)
    shares = data.promotions["traffic_share_by_region"]
    cover_new = sum(shares.get(r, 0) for r in event["regions"])
    cover_past = sum(shares.get(r, 0) for r in past["regions"]) if past else 0
    event_week = week_key(date.fromisoformat(event["start"]))
    past_week = week_key(date.fromisoformat(past["start"])) if past else None

    rule = ev.add("rule", "capacity rules", f"Headroom under {_pct(lim.headroom_min)} is tight and under 0% is short; "
                  f"proposals size capacity for {_pct(lim.headroom_target)} headroom; over {_pct(lim.over_headroom_min)} "
                  f"headroom with CPU p95 under {lim.over_cpu_p95_max:g}% is over-provisioned")
    ev_event = ev.add("promotion", "promotions calendar",
                      f"{event['id']} “{event['name']}” {event['start']} to {event['end']} ({event_week}), regions "
                      f"{', '.join(event['regions'])} = {_pct(cover_new)} of traffic")
    ev_past = ev.add("promotion", "promotions calendar",
                     f"{past['id']} “{past['name']}” {past['start']} to {past['end']} ({past_week}), regions "
                     f"{', '.join(past['regions'])} = {_pct(cover_past)} of traffic") if past else None
    ev_notes = ev.add("promotion_note", "promotions calendar", f"{event['id']} notes: {event['notes']}") \
        if event.get("notes") else None

    unknowns: list[str] = []
    if past is None:
        unknowns.append("No earlier promotion in the calendar, so no uplift can be measured; forecasts are baseline only.")
    else:
        new_regions = [r for r in event["regions"] if r not in past["regions"]]
        if new_regions:
            unknowns.append(f"{', '.join(new_regions)} have no promotion history; their uplift is assumed to match "
                            f"{', '.join(past['regions'])} per share of traffic.")

    services: list[ServiceForecast] = []
    for svc, cap in sorted(data.capacity.items(), key=lambda kv: (kv[1]["tier"], kv[0])):
        m = data.metrics.get(svc, {"weekly_peak_rps": {}, "cpu_p95_30d": 0})
        peaks = m["weekly_peak_rps"]
        pts = [(week_start(k).toordinal() / 7, v) for k, v in sorted(peaks.items()) if k != past_week]
        weeks = sorted(peaks)
        ev_cap = ev.add("capacity", "load tests and platform inventory",
                        f"{svc} (tier {cap['tier']}, {cap['owner']}): capacity {cap['capacity_rps']} rps, first "
                        f"constraint {cap['constraint']}, {cap['units']} × {cap['scaling_unit']} (max {cap['max_units']}), "
                        f"${cap['unit_cost_usd_month']} per {cap['scaling_unit']} a month, lead time "
                        f"{cap['lead_time_days']} day{'s' if cap['lead_time_days'] != 1 else ''}")
        if len(pts) < lim.min_weeks:
            ev_m = ev.add("metrics", "metrics platform", f"{svc}: only {len(pts)} usable weeks of peaks")
            services.append(ServiceForecast(svc, cap["tier"], cap["owner"], "unknown", cap["capacity_rps"],
                                            cap["constraint"], 0, None, None, None, None, m["cpu_p95_30d"], len(pts),
                                            [ev_m, ev_cap],
                                            f"{svc}: only {len(pts)} weeks of peaks (need {lim.min_weeks}), so no forecast."))
            unknowns.append(services[-1].unknown)
            continue
        slope, icept = fit(pts)
        at = lambda key: slope * week_start(key).toordinal() / 7 + icept    # noqa: E731
        base_event = at(event_week)
        missing = [k for k in all_weeks(weeks[0], weeks[-1]) if k not in peaks]
        ev_m = ev.add("metrics", "metrics platform",
                      f"{svc} weekly peaks {weeks[0]} to {weeks[-1]}: {len(peaks)} weeks"
                      + (f", missing {', '.join(missing)}" if missing else "")
                      + f"; latest {peaks[weeks[-1]]} rps; CPU p95 over 30 days {m['cpu_p95_30d']:g}%"
                      + (f"; {past_week} peak {peaks[past_week]} rps" if past_week in peaks else ""))
        if past is not None and past_week not in peaks:
            ev_b = ev.add("forecast", "computed in code",
                          f"{svc} baseline for {event_week}: {round(base_event)} rps (trend over {len(pts)} weeks); "
                          f"no {past_week} peak, so no promotion uplift and no forecast")
            note = (f"{svc} has no metrics for {past_week} ({past['id']}), so its promotion uplift cannot be measured; "
                    f"baseline alone would be {round(base_event)} rps.")
            services.append(ServiceForecast(svc, cap["tier"], cap["owner"], "unknown", cap["capacity_rps"],
                                            cap["constraint"], round(base_event), None, None, None, None,
                                            m["cpu_p95_30d"], len(pts), [ev_m, ev_cap, ev_b], note))
            unknowns.append(note)
            continue
        if past is not None and cover_past > 0:
            u_past = peaks[past_week] / at(past_week)
            uplift = 1 + max(u_past - 1, 0) / cover_past * cover_new
        else:
            u_past, uplift = None, 1.0
        fc = base_event * uplift
        head = (cap["capacity_rps"] - fc) / cap["capacity_rps"]
        if head < 0:
            band = "short"
        elif head < lim.headroom_min:
            band = "tight"
        elif head > lim.over_headroom_min and m["cpu_p95_30d"] < lim.over_cpu_p95_max:
            band = "over_provisioned"
        else:
            band = "ok"
        ev_f = ev.add("forecast", "computed in code",
                      f"{svc} forecast for {event_week}: baseline {round(base_event)} rps (trend over {len(pts)} weeks "
                      f"without a promotion)"
                      + (f"; {past_week} uplift {u_past:.2f}x over a baseline of {round(at(past_week))} rps" if u_past else "")
                      + f"; scaled uplift {uplift:.2f}x; forecast {round(fc)} rps against {cap['capacity_rps']} rps "
                        f"= headroom {_pct(head)} ({band.replace('_', '-')})")
        services.append(ServiceForecast(svc, cap["tier"], cap["owner"], band, cap["capacity_rps"], cap["constraint"],
                                        round(base_event), peaks.get(past_week), round(uplift, 3), round(fc),
                                        round(head, 4), m["cpu_p95_30d"], len(pts),
                                        [x for x in (ev_m, ev_cap, ev_f, ev_event, ev_past, rule) if x]))

    proposals = _proposals(services, data, event, lim, ev, rule)
    known = [s for s in services if s.headroom is not None]
    first = min(known, key=lambda s: s.headroom).service if known else None
    scale = [p for p in proposals if p.kind == "scale_up"]
    kpis = {
        "first_constraint_forecast_rps": next((s.forecast_rps for s in services if s.service == first), None),
        "first_constraint_uplift": next((s.uplift for s in services if s.service == first), None),
        "services": len(services), "short_or_tight": sum(s.band in ("short", "tight") for s in services),
        "over_provisioned": sum(s.band == "over_provisioned" for s in services),
        "unknown": sum(s.band == "unknown" for s in services),
        "proposal_cost_usd_month": sum(p.monthly_cost_usd for p in scale),
        "rightsizing_saving_usd_month": -sum(p.monthly_cost_usd for p in proposals if p.kind == "rightsize"),
        "weeks": len(all_weeks(*_span(data))),
    }
    body = json.dumps({"event": event["id"], "services": [asdict(s) for s in services],
                       "proposals": [asdict(p) for p in proposals]}, sort_keys=True)
    plan_id = "CAP-" + hashlib.sha256(body.encode()).hexdigest()[:10]
    if ev_notes:
        for s in services:
            if s.band in ("short", "tight"):
                s.evidence.append(ev_notes)
    return Plan(plan_id, str(data.as_of), event, past, services, proposals, unknowns, first, kpis, ev.items)


def _span(data: CapacityData) -> tuple[str, str]:
    keys = sorted({k for m in data.metrics.values() for k in m["weekly_peak_rps"]})
    return keys[0], keys[-1]


def all_weeks(first: str, last: str) -> list[str]:
    out, d = [], week_start(first)
    while d <= week_start(last):
        out.append(week_key(d))
        d += timedelta(days=7)
    return out


def _proposals(services, data, event, lim, ev, rule) -> list[Proposal]:
    out = []
    start = date.fromisoformat(event["start"])
    for s in services:
        if s.band not in ("short", "tight", "over_provisioned"):
            continue
        cap = data.capacity[s.service]
        per_unit = cap["capacity_rps"] / cap["units"]
        need = s.forecast_rps / (1 - lim.headroom_target)
        units = max(1, math.ceil(need / per_unit - 1e-9))
        capped = units > cap["max_units"]
        units = min(units, cap["max_units"])
        if s.band == "over_provisioned" and units >= cap["units"]:
            continue
        kind = "rightsize" if s.band == "over_provisioned" else "scale_up"
        after = round(per_unit * units)
        cost = (units - cap["units"]) * cap["unit_cost_usd_month"]
        apply_by = str(start - timedelta(days=cap["lead_time_days"])) if kind == "scale_up" else ""
        ev_p = ev.add("proposal", "computed in code",
                      f"{s.service}: {cap['scaling_unit']} {cap['units']} → {units} gives {after} rps, headroom "
                      f"{_pct((after - s.forecast_rps) / after)} at the forecast peak; ${abs(cost)} a month "
                      f"{'more' if cost > 0 else 'less'}" + (f"; apply by {apply_by}" if apply_by else "")
                      + (f"; capped at the maximum of {cap['max_units']}" if capped else ""))
        out.append(Proposal(f"PROP-{s.service}", s.service, kind, cap["scaling_unit"], cap["units"], units, after,
                            round((after - s.forecast_rps) / after, 4), cost, apply_by, s.owner,
                            [ev_p] + [e for e in s.evidence if e != rule][:3] + [rule], capped))
    return out
