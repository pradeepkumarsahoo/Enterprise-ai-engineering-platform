# Author: Pradeep Sahoo
"""The data quality check as a single HTML page, in the layout of the prototype's Data pipelines screen.

Built only from the run result and the approval status. Static and self-contained; light and dark
themes follow the viewer's system setting.
"""
from __future__ import annotations

from html import escape as e

from ecc_core.page import CSS, badge

STATUS = {"failed": ("crit", "Failed"), "late": ("warn", "Late"), "failing": ("warn", "Failing"), "healthy": ("ok", "Healthy")}
BAND = {"high": "crit", "medium-high": "accent", "medium": "warn", "low": "neutral"}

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
.lineage { display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0,1fr); gap:10px; margin-top:10px; }
.node { background:var(--surface-2); border:1px solid var(--line); border-radius:8px; padding:10px 12px; font-size:13px; }
.node b { display:block; font-family:var(--f-display); font-size:14px; }
.node.bad { border-color:var(--crit); background:var(--crit-soft); }
code { font-family:var(--f-mono); font-size:12px; }
ul.points { margin:6px 0 0; padding-left:18px; font-size:13px; } ul.points li { margin:2px 0; }
.item { border-top:1px solid var(--line); padding:10px 0; } .item:first-of-type { border-top:0; }
.item p { margin:4px 0 0; font-size:13px; }
.side > .panel { margin-bottom:16px; }
"""

_POINT_TEXT = {"root_failed": "run failed or was skipped today", "change_on_root": "a recent change touched it",
               "error_matches": "the error matches the change", "size_matches": "its share of rows matches the drop",
               "column_matches": "the change names the failing column"}


def _short(h: dict) -> str:
    if h["latest_run"].startswith(("skipped", "failed")):
        return h["latest_run"].split(": ")[0].replace(" at ", " ")
    return h["detail"].split(" vs")[0].split(" (")[0] if h["status"] != "healthy" else "healthy"


def report_html(r: dict, st: dict) -> str:
    k = r["kpis"]
    pipes = {h["pipeline"]: h for h in r["pipelines"]}
    bad = [h for h in r["pipelines"] if h["status"] != "healthy"]
    reports = {x["report"]: x for x in r["reports"]}
    kpis = (
        f'<div class="panel kpi"><span class="label">Pipelines monitored</span><span class="value">{k["pipelines"]}</span>'
        f'<span class="delta">{k["checks"]} quality checks</span><span class="src">from pipeline catalogue</span></div>'
        f'<div class="panel kpi"><span class="label">Late or failed today</span><span class="value">{k["late_or_failed"]}</span>'
        f'<span class="delta bad">{k["feed_report"]} feed a report directly</span>'
        f'<span class="src">from {k["pipelines"]} run records</span></div>'
        f'<div class="panel kpi"><span class="label">Checks failing</span><span class="value">{k["failing_checks"]}</span>'
        f'<span class="delta">of {k["checks"]}</span><span class="src">rules in code</span></div>'
        f'<div class="panel kpi"><span class="label">Reports affected</span><span class="value">{k["reports_affected"]}</span>'
        f'<span class="delta bad">owners not yet told</span><span class="src">from lineage graph</span></div>')

    shown = bad + sorted((pipes[u] for h in bad for u in h["upstream"] if u in pipes and pipes[u]["status"] == "healthy"),
                         key=lambda h: h["pipeline"])
    seen, rows = set(), ""
    for h in shown:
        if h["pipeline"] in seen:
            continue
        seen.add(h["pipeline"])
        feeds = "<br>".join(e(reports[f]["name"] if f in reports else f) for f in h["feeds"]) or f'{h["downstream"]} pipeline{"" if h["downstream"] == 1 else "s"}'
        rows += (f'<tr><td>{e(h["pipeline"])}</td><td>{e(h["owner"])}</td><td class="num">{e(h["due"])}</td>'
                 f'<td>{e(h["detail"].split(" (")[0]) if h["status"] != "healthy" else "—"}</td><td>{feeds}</td>'
                 f'<td>{badge(h["status"], None, STATUS)}</td></tr>')
    lead = next((t for t in r["traces"] if t["lead"] and pipes[t["pipeline"]]["feeds"]), None) or \
        next((t for t in r["traces"] if t["lead"]), None)
    lineage = ""
    if lead:
        nodes = ""
        for n in lead["path"]:
            if n in pipes:
                h = pipes[n]
                nodes += (f'<div class="node{" bad" if h["status"] != "healthy" else ""}"><b>{e(n)}</b>'
                          f'{e(_short(h))}</div>')
            else:
                nodes += f'<div class="node"><b>{e(n)}</b>source database</div>'
        for f in pipes[lead["pipeline"]]["feeds"][:1]:
            rep = reports.get(f)
            if rep:
                nodes += f'<div class="node"><b>{e(rep["name"])}</b>due {e(rep["due"])}</div>'
        lineage = f'<h2 style="margin-top:16px">Lineage · {e(lead["pipeline"])}</h2><div class="lineage">{nodes}</div>'
    table = (f'<section class="panel"><div class="panel-h"><h2>Pipeline health</h2>'
             f'<span class="sub">detected before report users notice</span></div><div class="scroll"><table>'
             f'<tr><th>Pipeline</th><th>Owner</th><th>Due</th><th>Check failed</th><th>Feeds</th><th>Status</th></tr>'
             f'{rows}</table></div>{lineage}'
             f'<p class="sub">{k["healthy"]} pipelines pass every check; healthy ones are listed here only when they feed a '
             f'pipeline that is not healthy.</p></section>')

    traces = ""
    for t in r["traces"]:
        c = t["lead"]
        if c:
            pts = "".join(f'<li>{e(_POINT_TEXT[p])} <span class="mono">+{v:g}</span></li>' for p, v in c["points"])
            traces += (f'<div class="item"><b>{e(t["pipeline"])}</b> → likely <code>{e(c["root"])}</code>'
                       + (f' after {e(c["change"])}' if c["change"] else "")
                       + f' {badge(BAND[c["band"]], c["band"].capitalize() + " · " + format(c["confidence"], "g"))}'
                       f'<p>{e(c["summary"])}.</p><ul class="points">{pts}</ul></div>')
        else:
            traces += (f'<div class="item"><b>{e(t["pipeline"])}</b> → {badge("neutral", "Cause not established")}'
                       + (f'<p class="sub">Changes in the window outside its lineage: {e(", ".join(t["unrelated_changes"]))}.</p>'
                          if t["unrelated_changes"] else "") + '</div>')
    unknown = "".join(f"<li>{e(u)}</li>" for u in r["could_not_establish"]) or "<li>Nothing.</li>"
    states = {}
    if st.get("check_id") == r["check_id"]:
        states = {x["id"]: x["state"] for x in st.get("notices", []) + st.get("reruns", [])}
    side = (f'<section class="panel"><div class="panel-h"><h2>Traced upstream</h2>'
            f'<span class="sub">confidence by points, in code</span></div>{traces}'
            f'<h3 style="margin-top:8px">Could not establish</h3><ul class="clean">{unknown}</ul></section>')
    if r["reruns"]:
        items = "".join(f'<div class="item"><b>{e(x["id"])}</b> · {e(x["approver_team"])}<p>Once {e(x["precondition"])}.</p>'
                        f'<span class="sub">{e(states.get(x["id"], "awaiting approval"))}</span></div>' for x in r["reruns"])
        side += (f'<section class="panel"><div class="panel-h"><h2>Rerun requests</h2>{badge("warn", "Owner approves")}</div>'
                 f'{items}<p class="sub">In lineage order; the orchestrator runs each one once approved. Nothing runs from '
                 f'here.</p></section>')
    if r["notices"]:
        items = "".join(f'<div class="item"><b>{e(n["to_team"])}</b> · {e(n["subject"])}'
                        f'<p>{e(n["body"]) or "<span class=sub>No text passed validation.</span>"}</p>'
                        f'<span class="sub">{e(states.get(n["id"], "awaiting approval"))} · {e(n["id"])}</span></div>'
                        for n in r["notices"])
        side += (f'<section class="panel"><div class="panel-h"><h2>Notices to report owners</h2>'
                 f'{badge("warn", "Data platform approves")}</div>{items}</section>')
    side += (f'<section class="panel"><div class="panel-h"><h2>Agent summary</h2>{badge("warn", "Needs review")}</div>'
             f'<p>{e(r["summary"]) or "<span class=sub>No summary passed validation.</span>"}</p></section>')

    ev = "".join(f'<li><b class="mono">{e(x["id"])}</b> {e(x["summary"])}</li>' for x in r["evidence"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Data quality and freshness · {e(r["as_of"])}</title>
<style>{CSS}{EXTRA_CSS}</style></head>
<body><main>
<header><div><div class="eyebrow">Data pipelines</div>
<h1>Data quality and freshness</h1>
<p class="sub">Checks run in code against the pipeline catalogue: freshness, volume, completeness, schema and null rates.
Failures are traced upstream through lineage and change records; the agent drafts the notice to the people who use the
data. Check <span class="mono">{e(r["check_id"])}</span> · as of {e(r["as_of"])} · provider
<span class="mono">{e(r["provider"])}</span>.</p></div>
<div class="badges">{badge("accent", "Synthetic pipeline runs")}</div></header>
<div class="grid g-4">{kpis}</div>
<div class="grid g-main"><div class="side">{table}</div><div class="side">{side}</div></div>
<section class="panel"><h2>Evidence</h2><ul class="clean">{ev}</ul></section>
<footer>Generated by Engineering Command Centre · use case 9 · synthetic data · Author: Pradeep Sahoo</footer>
</main></body></html>
"""
