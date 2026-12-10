# Author: Pradeep Sahoo
"""DR readiness as a single HTML page, in the layout of the prototype's Resilience & DR screen.

Built only from the run result and the approval status. Static and self-contained; light and dark
themes follow the viewer's system setting.
"""
from __future__ import annotations

from datetime import date
from html import escape as e

from ecc_core.page import CSS, badge

STATUS = {"untested": ("crit", "Untested"), "missed_rto": ("warn", "Missed RTO"), "missed_rpo": ("warn", "Missed RPO"),
          "stale": ("warn", "Stale"), "unknown": ("neutral", "Not established"), "meets": ("ok", "Meets")}

EXTRA_CSS = """
.g-4 { grid-template-columns:repeat(4,minmax(0,1fr)); }
.g-main { grid-template-columns:minmax(0,7fr) minmax(0,5fr); }
@media (max-width: 960px) { .g-4 { grid-template-columns:repeat(2,minmax(0,1fr)); } .g-main { grid-template-columns:minmax(0,1fr); } }
.kpi .label { color:var(--muted); font-size:12px; }
.kpi .value { display:block; font-family:var(--f-display); font-size:30px; font-weight:600; margin:2px 0; }
.kpi .delta { display:block; font-size:13px; }
.kpi .bad { color:var(--crit); }
.kpi .src { display:block; color:var(--muted); font-size:11px; font-family:var(--f-mono); margin-top:6px; }
td.num { font-family:var(--f-mono); white-space:nowrap; }
.finding { border-left:3px solid var(--blue); background:var(--blue-soft); padding:8px 12px; border-radius:6px; margin-top:10px; font-size:13px; }
.finding.unverified { border-left-color:var(--muted); background:var(--surface-2); }
code { font-family:var(--f-mono); font-size:12px; }
ol.steps { margin:6px 0 0; padding-left:20px; } ol.steps li { margin:2px 0; }
.fixed { color:var(--ok); font-weight:600; }
.side > .panel { margin-bottom:16px; }
"""


def _when(s: dict) -> str:
    if not s["last_drill_date"]:
        return "Never"
    if s["status"] == "stale":
        return f"{round(s['age_days'] / 30.4)} mo ago"
    d = date.fromisoformat(s["last_drill_date"])
    return f"{d:%b} {d.day}, {d.year}"


def _mins(v: int | None) -> str:
    if v is None:
        return "—"
    return f"{v // 60} h {v % 60} min".replace(" 0 min", "") if v >= 60 else f"{v} min"


def _code(text: str, names: list[str]) -> str:
    out = e(text)
    for n in names:
        if n:
            out = out.replace(e(n), f"<code>{e(n)}</code>")
    return out


def report_html(r: dict, st: dict) -> str:
    k = r["kpis"]
    kpis = (
        f'<div class="panel kpi"><span class="label">Tier-0 and tier-1 services</span><span class="value">{k["in_scope"]}</span>'
        f'<span class="delta">each needs a yearly drill</span><span class="src">from service catalogue</span></div>'
        f'<div class="panel kpi"><span class="label">Drilled in the review window</span>'
        f'<span class="value">{k["drilled_recently"]} of {k["in_scope"]}</span>'
        f'<span class="delta bad">{k["untested_or_stale"]} untested or stale</span><span class="src">from drill records</span></div>'
        f'<div class="panel kpi"><span class="label">Met recovery-time target</span>'
        f'<span class="value">{k["met_rto"]} of {k["drilled_recently"]}</span>'
        f'<span class="delta bad">in the last drill</span><span class="src">measured, not estimated</span></div>'
        f'<div class="panel kpi"><span class="label">Plans with broken steps</span><span class="value">{k["broken_plans"]}</span>'
        f'<span class="delta bad">would fail in a real recovery</span><span class="src">checked against inventory and change records</span></div>')

    rows = "".join(
        f'<tr><td>{e(s["service"])}</td><td class="num">{_mins(s["rto_min"])}</td><td>{e(_when(s))}</td>'
        f'<td class="num">{_mins(s["measured_rto_min"])}</td>'
        f'<td class="num">{s["rpo_min"]} / {s["measured_rpo_min"] if s["measured_rpo_min"] is not None else "—"}</td>'
        f'<td>{badge(s["status"], None, STATUS)}</td></tr>' for s in r["services"])
    notes = ""
    for f in r["findings"]:
        head = "Broken step" if f["severity"] == "broken" else "Unverified step"
        notes += (f'<div class="finding{"" if f["severity"] == "broken" else " unverified"}"><b>{head} · {e(f["plan"])} '
                  f'step {f["step"]}.</b> {_code(f["text"], [f["resource"]])}: {_code(f["detail"], [f["resource"]])}.'
                  + (f' Corrected in the drill request: <span class="fixed">{e(f["corrected_text"])}</span>.'
                     if f["corrected_text"] else "") + '</div>')
    table = (f'<section class="panel"><div class="panel-h"><h2>Recovery readiness</h2>'
             f'<span class="sub">RTO = time to recover · RPO = data loss allowed (min)</span></div>'
             f'<div class="scroll"><table><tr><th>Service</th><th>RTO target</th><th>Last drill</th><th>Measured</th>'
             f'<th>RPO target / actual</th><th>Status</th></tr>{rows}</table></div>{notes}</section>')

    states = {d["id"]: d["state"] for d in st.get("drills", [])} if st.get("review_id") == r["review_id"] else {}
    side = ""
    if r["drills"]:
        p = r["drills"][0]
        steps = "".join(f'<li>{"<span class=fixed>" if n in p["corrected_steps"] else ""}{e(s)}'
                        f'{" (corrected)</span>" if n in p["corrected_steps"] else ""}</li>'
                        for n, s in enumerate(p["steps"], start=1))
        side += (f'<section class="panel"><div class="panel-h"><h2>Proposed drill · {e(p["id"])}</h2>'
                 f'{badge("warn", "Sandbox only")}</div><table><tr><th>Setting</th><th>Value</th></tr>'
                 f'<tr><td>Target</td><td>{e(p["target"])}</td></tr><tr><td>Scenario</td><td>{e(p["scenario"])}</td></tr>'
                 f'<tr><td>Window</td><td>{p["window_min"]} min, hard stop {p["hard_stop_min"]} min</td></tr>'
                 f'<tr><td>Abort if</td><td>{e(", or ".join(p["abort_if"]))}</td></tr>'
                 f'<tr><td>Measures</td><td>{e(", ".join(p["measures"])).capitalize()}</td></tr>'
                 f'<tr><td>Approver</td><td>{e(p["approver_team"])} lead or service owner · '
                 f'<span class="sub">{e(states.get(p["id"], "awaiting approval"))}</span></td></tr></table>'
                 f'<h3 style="margin-top:12px">Steps, from {e(p["plan"])}</h3><ol class="steps">{steps}</ol>'
                 + (f'<p class="sub">{e(p["rationale"])}</p>' if p["rationale"] else "")
                 + '<p class="sub">Drafted from the DR plan; steps that use retired infrastructure are corrected in code. '
                   'Once approved, the drill runs through the Chaos engineering module. Nothing runs from here.</p></section>')
        more = "".join(f'<li><b>{e(d["id"])}</b> {e(d["reason"])} · {d["window_min"]} min, hard stop {d["hard_stop_min"]} min'
                       f' · <span class="sub">{e(states.get(d["id"], "awaiting approval"))}</span>'
                       + (f'<br><span class="sub">{e(d["rationale"])}</span>' if d["rationale"] else "") + '</li>'
                       for d in r["drills"][1:])
        if more or r["blocked"]:
            side += (f'<section class="panel"><h2>Next drill requests</h2><ul class="clean">{more}</ul>'
                     + (f'<p class="sub">Due but blocked, no DR plan: {e(", ".join(r["blocked"]))}.</p>' if r["blocked"] else "")
                     + '</section>')
    unknown = "".join(f"<li>{e(u)}</li>" for u in r["could_not_establish"]) or "<li>Nothing.</li>"
    side += (f'<section class="panel"><div class="panel-h"><h2>Agent summary</h2>{badge("warn", "Needs review")}</div>'
             f'<p>{e(r["summary"]) or "<span class=sub>No summary passed validation.</span>"}</p>'
             f'<h3>Could not establish</h3><ul class="clean">{unknown}</ul></section>')

    ev = "".join(f'<li><b class="mono">{e(x["id"])}</b> {e(x["summary"])}</li>' for x in r["evidence"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Disaster recovery readiness · {e(r["as_of"])}</title>
<style>{CSS}{EXTRA_CSS}</style></head>
<body><main>
<header><div><div class="eyebrow">Resilience &amp; DR</div>
<h1>Disaster recovery readiness</h1>
<p class="sub">Recovery targets come from the service catalogue. Measured times come only from recorded drills, so a plan
that has never been run shows as untested, not as compliant. Review <span class="mono">{e(r["review_id"])}</span> · as of
{e(r["as_of"])} · provider <span class="mono">{e(r["provider"])}</span>.</p></div>
<div class="badges">{badge("accent", "Synthetic drill records")}</div></header>
<div class="grid g-4">{kpis}</div>
<div class="grid g-main"><div>{table}</div><div class="side">{side}</div></div>
<section class="panel"><h2>Evidence</h2><ul class="clean">{ev}</ul></section>
<footer>Generated by Engineering Command Centre · use case 7 · synthetic data · Author: Pradeep Sahoo</footer>
</main></body></html>
"""
