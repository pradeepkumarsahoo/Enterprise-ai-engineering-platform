# Author: Pradeep Sahoo
"""Capacity plan as a single HTML page, in the layout of the prototype's Capacity planning screen.

Built only from the run result and the approval status. Static and self-contained; light and dark
themes follow the viewer's system setting.
"""
from __future__ import annotations

from html import escape as e

from ecc_core.charts import CSS as CHART_CSS, line_chart
from ecc_core.page import CSS, badge

BANDS = {"short": ("crit", "Short"), "tight": ("warn", "Tight"), "ok": ("ok", "OK"),
         "over_provisioned": ("blue", "Over-provisioned"), "unknown": ("neutral", "Unknown")}

EXTRA_CSS = """
.g-4 { grid-template-columns:repeat(4,minmax(0,1fr)); }
.g-main { grid-template-columns:minmax(0,7fr) minmax(0,5fr); }
@media (max-width: 960px) { .g-4 { grid-template-columns:repeat(2,minmax(0,1fr)); } .g-main { grid-template-columns:minmax(0,1fr); } }
.kpi .label { color:var(--muted); font-size:12px; }
.kpi .value { display:block; font-family:var(--f-display); font-size:30px; font-weight:600; margin:2px 0; }
.kpi .src { display:block; color:var(--muted); font-size:11px; font-family:var(--f-mono); margin-top:6px; }
td.num { text-align:right; font-family:var(--f-mono); white-space:nowrap; }
.neg { color:var(--crit); }
.formula { font-family:var(--f-mono); font-size:12px; background:var(--surface-2); border-radius:8px; padding:8px 12px; margin:12px 0; color:var(--muted); }
details { margin-top:8px; } summary { cursor:pointer; color:var(--muted); font-size:12px; }
"""


def _money(v: int) -> str:
    return f"{'+' if v > 0 else '−' if v < 0 else ''}${abs(v):,}"


def report_html(r: dict, st: dict) -> str:
    k = r["kpis"]
    first = next((s for s in r["services"] if s["service"] == r["first_constraint"]), None)
    kpis = (
        f'<div class="panel kpi"><span class="label">Forecast peak · {e(r["first_constraint"] or "—")}</span>'
        f'<span class="value">{first["forecast_rps"]:,} rps</span>'
        f'<span class="src">{first["uplift"]:.1f}× uplift · {k["weeks"]} weeks + promotions calendar</span></div>'
        if first else '<div class="panel kpi"><span class="label">Forecast peak</span><span class="value">—</span></div>')
    kpis += (f'<div class="panel kpi"><span class="label">Short of capacity or tight</span>'
             f'<span class="value">{k["short_or_tight"]} of {k["services"]}</span>'
             f'<span class="src">{k["unknown"]} without a forecast</span></div>'
             f'<div class="panel kpi"><span class="label">Over-provisioned</span><span class="value">{k["over_provisioned"]}</span>'
             f'<span class="src">rightsizing proposals</span></div>'
             f'<div class="panel kpi"><span class="label">Cost of proposals</span>'
             f'<span class="value">{_money(k["proposal_cost_usd_month"])}</span>'
             f'<span class="src">a month · offset by {_money(-k["rightsizing_saving_usd_month"])} rightsizing · estimate</span></div>')

    chart = ""
    if first:
        ev = next((x for x in r["evidence"] if x["kind"] == "metrics" and x["summary"].startswith(first["service"])), None)
        peaks = r.get("chart", {}).get(first["service"])
        if peaks:
            labels = [w.split("-")[1] for w in peaks["weeks"]] + [r["event"]["start"][5:]]
            values = peaks["values"] + [first["forecast_rps"]]
            svg = line_chart(values, labels, limit=first["capacity_rps"],
                             limit_label=f"capacity {first['capacity_rps']:,} rps ({first['constraint']})",
                             unit=" rps", highlight=len(values) - 1, markers={len(values) - 1: "forecast"},
                             aria=f"{first['service']} weekly peak requests per second, with the forecast and capacity")
            rows = "".join(f"<tr><td>{e(lab)}</td><td class='num'>{v if v is not None else '—'}</td></tr>"
                           for lab, v in zip(peaks["weeks"] + [r["event"]["id"]], values))
            chart = (f'<section class="panel"><div class="panel-h"><h2>{e(first["service"])} · weekly peak requests</h2>'
                     f'<span class="sub">rps · last point is the {e(r["event"]["start"])} forecast</span></div>{svg}'
                     f'<details><summary>Show as table</summary><table><tr><th>Week</th><th>Peak rps</th></tr>{rows}'
                     f'</table></details>'
                     + (f'<p class="sub mono">{e(ev["id"])} · {e(ev["summary"])}</p>' if ev else "") + '</section>')

    props = {p["service"]: p for p in r["proposals"]}
    rows = ""
    for s in r["services"]:
        p = props.get(s["service"])
        head = f'{s["headroom"]:.0%}' if s["headroom"] is not None else "—"
        fc = f'{s["forecast_rps"]:,}' if s["forecast_rps"] is not None else "—"
        neg = " neg" if s["headroom"] is not None and s["headroom"] < 0 else ""
        change = f'{p["units_from"]} → {p["units_to"]} {p["scaling_unit"]}' if p else "—"
        rows += (f'<tr><td>{e(s["service"])}</td><td class="num">{s["capacity_rps"]:,}</td><td class="num">{fc}</td>'
                 f'<td class="num{neg}">{head}</td><td>{badge(s["band"], None, BANDS)}</td>'
                 f'<td>{e(s["constraint"])}</td><td>{e(change)}</td></tr>')
    table = (f'<section class="panel"><div class="panel-h"><h2>Headroom at the forecast peak</h2>'
             f'<span class="sub">tier-0 to tier-2 services</span></div><div class="scroll"><table><tr><th>Service</th>'
             f'<th>Capacity rps</th><th>Forecast rps</th><th>Headroom</th><th>Band</th><th>Constraint</th>'
             f'<th>Proposal</th></tr>{rows}</table></div>'
             '<div class="formula">forecast = trend baseline × promotion uplift (last event, scaled by share of traffic)<br>'
             'headroom = (capacity − forecast) ÷ capacity · computed in code</div></section>')

    states = {p["id"]: p["state"] for p in st.get("proposals", [])} if st.get("plan_id") == r["plan_id"] else {}
    plist = "".join(
        f'<li><b>{e(p["id"])}</b> {p["units_from"]} → {p["units_to"]} {e(p["scaling_unit"])} · '
        f'{_money(p["monthly_cost_usd"])}/month' + (f' · apply by {e(p["apply_by"])}' if p["apply_by"] else "")
        + f' · <span class="sub">{e(states.get(p["id"], "awaiting platform approval"))}</span>'
        + (f'<br><span class="sub">{e(p["rationale"])}</span>' if p["rationale"] else "") + '</li>'
        for p in r["proposals"]) or "<li>None.</li>"
    unknown = "".join(f"<li>{e(u)}</li>" for u in r["could_not_establish"]) or "<li>Nothing.</li>"
    side = (f'<section class="panel"><div class="panel-h"><h2>Agent summary</h2>{badge("warn", "Needs review")}</div>'
            f'<p>{e(r["summary"]) or "<span class=sub>No summary passed validation.</span>"}</p>'
            f'<h3>Could not establish</h3><ul class="clean">{unknown}</ul>'
            f'<h3 style="margin-top:12px">Scaling proposals</h3><ul class="clean">{plist}</ul>'
            '<p class="sub">The platform team approves each change and its own pipeline applies it. '
            'Over-provisioned services are also FinOps rightsizing candidates.</p></section>')

    ev = "".join(f'<li><b class="mono">{e(x["id"])}</b> {e(x["summary"])}</li>' for x in r["evidence"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Capacity plan · {e(r["event"]["name"])}</title>
<style>{CSS}{CHART_CSS}{EXTRA_CSS}</style></head>
<body><main>
<header><div><div class="eyebrow">Capacity planning</div>
<h1>Peak readiness · {e(r["event"]["name"])}, {e(r["event"]["start"])} to {e(r["event"]["end"])}</h1>
<p class="sub">Forecasts are computed in code from {k["weeks"]} weeks of metrics and the promotions calendar. The agent
explains them and drafts the reasons for scaling proposals; it changes nothing. Plan <span class="mono">{e(r["plan_id"])}</span>
· as of {e(r["as_of"])} · provider <span class="mono">{e(r["provider"])}</span>.</p></div>
<div class="badges">{badge("accent", "Synthetic telemetry")}</div></header>
<div class="grid g-4">{kpis}</div>
<div class="grid g-main"><div>{chart}{table}</div>{side}</div>
<section class="panel"><h2>Evidence</h2><ul class="clean">{ev}</ul></section>
<footer>Generated by Engineering Command Centre · use case 6 · synthetic data · Author: Pradeep Sahoo</footer>
</main></body></html>
"""
