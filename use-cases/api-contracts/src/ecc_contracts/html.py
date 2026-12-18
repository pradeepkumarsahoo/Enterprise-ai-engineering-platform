# Author: Pradeep Sahoo
"""The contract check as a single HTML page, in the layout of the prototype's API contracts screen.

Built only from the run result and the approval status. Static and self-contained; light and dark
themes follow the viewer's system setting.
"""
from __future__ import annotations

from html import escape as e

from ecc_core.page import CSS, badge

IMPACT = {"test_fails": ("warn", "Test fails"), "breaks_silently": ("crit", "Breaks silently"),
          "breaks_with_error": ("crit", "Breaks with error"), "unknown": ("neutral", "Unknown"), "safe": ("ok", "Safe")}

EXTRA_CSS = """
.g-4 { grid-template-columns:repeat(4,minmax(0,1fr)); }
.g-main { grid-template-columns:minmax(0,7fr) minmax(0,5fr); }
@media (max-width: 960px) { .g-4 { grid-template-columns:repeat(2,minmax(0,1fr)); } .g-main { grid-template-columns:minmax(0,1fr); } }
.kpi .label { color:var(--muted); font-size:12px; }
.kpi .value { display:block; font-family:var(--f-display); font-size:30px; font-weight:600; margin:2px 0; }
.kpi .delta { display:block; font-size:13px; }
.kpi .bad { color:var(--crit); }
.kpi .src { display:block; color:var(--muted); font-size:11px; font-family:var(--f-mono); margin-top:6px; }
.diff { font-family:var(--f-mono); font-size:12.5px; border:1px solid var(--line); border-radius:8px; overflow-x:auto; margin-bottom:12px; }
.diff div { white-space:pre; padding:2px 12px; }
.diff .del { background:var(--crit-soft); } .diff .add { background:var(--ok-soft); }
.diff .c { color:var(--muted); }
.finding { border-left:3px solid var(--blue); background:var(--blue-soft); padding:8px 12px; border-radius:6px; margin:10px 0; font-size:13px; }
code { font-family:var(--f-mono); font-size:12px; }
ol.plan { margin:6px 0 0; padding-left:20px; } ol.plan li { margin:4px 0; }
.notice { border-top:1px solid var(--line); padding:10px 0; } .notice:first-of-type { border-top:0; }
.notice p { margin:4px 0 0; font-size:13px; }
.side > .panel { margin-bottom:16px; }
"""


def _row(f: dict, fmt: str) -> str:
    if fmt == "protobuf":
        return f"{f['type']:<7} {f['name']:<12} = {f['number']};"
    return f"{f['name']}: {f['type']}  ({f['in']}{', required' if f.get('required') else ''})"


def _diff(c: dict) -> str:
    """Published schema against the proposed one, line by line, with the rule that fired as a comment."""
    key = lambda f: (f["name"], f.get("in", ""))   # noqa: E731
    new = {key(f): f for f in c["new_fields"]}
    renamed = {(f["renamed_from"], f.get("in", "")): f for f in c["new_fields"] if f.get("renamed_from")}
    kinds = {(f["field"], f["kind"]) for f in c["field_changes"]}
    fmt = c["format"]
    head = f"message {c['contract']} {{" if fmt == "protobuf" else f"{c['contract']}:"
    lines, shown = [f'<div>{e(head)}</div>'], set()

    def line(cls: str, mark: str, text: str, note: str = "") -> None:
        lines.append(f'<div class="{cls}">{mark} {e(text)}' + (f'   <span class="c">// {e(note)}</span>' if note else "")
                     + "</div>")

    for f in c["old_fields"]:
        k = key(f)
        if k in new:
            g = new[k]
            shown.add(k)
            if _row(f, fmt) == _row(g, fmt):
                line("", " ", "  " + _row(f, fmt))
            else:
                changed = [x for n, x in kinds if n == f["name"] and x in ("type_changed", "number_changed", "made_required")]
                line("del", "-", "  " + _row(f, fmt))
                line("add", "+", "  " + _row(g, fmt), ", ".join(x.replace("_", " ") for x in changed))
        elif k in renamed:
            g = renamed[k]
            shown.add(key(g))
            line("del", "-", "  " + _row(f, fmt))
            line("add", "+", "  " + _row(g, fmt), f"renamed from {f['name']}")
        else:
            line("del", "-", "  " + _row(f, fmt), "removed")
    for g in c["new_fields"]:
        if key(g) not in shown:
            required = g.get("in") == "request" and g.get("required")
            line("add", "+", "  " + _row(g, fmt), "new, required" if required else "new, optional")
    lines.append(f'<div>{"}" if fmt == "protobuf" else ""}</div>')
    return '<div class="diff">' + "".join(lines) + "</div>"


def _consumers(c: dict) -> str:
    fields = sorted({f["field"] for f in c["field_changes"] if f["breaking"]})
    rows = ""
    for x in c["consumers"]:
        reads = ("Unknown" if not x["observed"] else "Yes" if x["hit_fields"] else "No")
        if x["tests"]:
            test = "Yes" if (x["impact"] == "test_fails" or not x["hit_fields"]) else "Yes, not " + ", ".join(x["hit_fields"])
        else:
            test = "No" + (' <span class="sub">(catalogue says yes)</span>' if x["catalogue_tests"] else "")
        owner = e(x["owner"]) if x["owner"] else badge("crit", "No owner")
        name = e(x["consumer"]) + ("" if x["declared"] else " " + badge("warn", "Undeclared"))
        rows += (f'<tr><td>{name}</td><td>{owner}</td><td>{reads}</td><td>{test}</td>'
                 f'<td>{badge(x["impact"], None, IMPACT)}</td></tr>')
    return (f'<div class="scroll"><table><tr><th>Consumer</th><th>Owner</th><th>Reads {e(", ".join(fields))}</th>'
            f'<th>Contract test</th><th>Impact</th></tr>{rows}</table></div>')


def report_html(r: dict, st: dict) -> str:
    k = r["kpis"]
    br = [c for c in r["changes"] if c["classification"] == "breaking"]
    first = br[0] if br else None
    kpis = (
        f'<div class="panel kpi"><span class="label">Published contracts</span><span class="value">{k["contracts"]}</span>'
        f'<span class="delta">{k["events"]} events and {k["apis"]} APIs</span>'
        f'<span class="src">from schema registry + API specs</span></div>'
        f'<div class="panel kpi"><span class="label">Breaking changes proposed</span>'
        f'<span class="value">{k["breaking"]} of {k["changes"]}</span>'
        f'<span class="delta{" bad" if br else ""}">{e("in " + ", ".join(c["release"] for c in br)) if br else "none"}</span>'
        f'<span class="src">rules: rename, remove, retype, renumber, required</span></div>'
        f'<div class="panel kpi"><span class="label">Consumers affected</span>'
        f'<span class="value">{k["affected"]} of {k["consumers"]}</span>'
        f'<span class="delta bad">{k["unknown_usage"]} with unknown usage</span>'
        f'<span class="src">from catalogue + {k["trace_window_days"]} days of traces</span></div>'
        f'<div class="panel kpi"><span class="label">Contracts with consumer tests</span>'
        f'<span class="value">{k["tested_pct"]}%</span><span class="delta">{k["tested_contracts"]} of {k["contracts"]}</span>'
        f'<span class="src">from CI test registry</span></div>')

    main = ""
    for c in br:
        notes = "".join(
            f'<div class="finding"><b>Breaking · {e(f["kind"].replace("_", " "))}.</b> {e(f["detail"])}.</div>'
            for f in c["field_changes"] if f["breaking"])
        main += (f'<section class="panel"><div class="panel-h"><h2>{e(c["file"] or c["contract"])}</h2>'
                 f'<span class="mono sub">{e(c["from_version"])} → {e(c["to_version"])} · {e(c["pr"])}</span></div>'
                 f'{_diff(c)}{notes}{_consumers(c)}</section>')
    others = "".join(
        f'<tr><td class="mono">{e(c["id"])}</td><td>{e(c["contract"])}</td><td class="mono">{e(c["from_version"])} → '
        f'{e(c["to_version"])}</td><td>{e(c["release"])}</td><td>{e(c["headline"])}</td><td>{len(c["consumers"])}</td>'
        f'<td>{badge("crit", "Breaking") if c["classification"] == "breaking" else badge("ok", "Not breaking")}</td></tr>'
        for c in r["changes"])
    main += (f'<section class="panel"><div class="panel-h"><h2>All proposed contract changes</h2>'
             f'<span class="sub">from open pull requests</span></div><div class="scroll"><table><tr><th>ID</th>'
             f'<th>Contract</th><th>Versions</th><th>Release</th><th>Change</th><th>Consumers</th><th>Result</th></tr>'
             f'{others}</table></div></section>')

    states = {n["id"]: n["state"] for n in st.get("notices", [])} if st.get("check_id") == r["check_id"] else {}
    side = ""
    for c in br:
        steps = "".join(f'<li>{e(s["text"])} <span class="sub">· {e(s["owner"])}</span></li>' for s in r["plans"][c["id"]])
        side += (f'<section class="panel"><div class="panel-h"><h2>Suggested migration · {e(c["contract"])}</h2>'
                 f'{badge("accent", "Draft")}</div><ol class="plan">{steps}</ol>'
                 f'<p class="sub">Expand, migrate, contract: worked out in code from the rules, traces and tests. '
                 f'Consumers own their migration.</p></section>')
    if r["notices"]:
        items = "".join(
            f'<div class="notice"><b>{e(n["to_team"])}</b> · {e(n["consumer"])} {badge(n["impact"], None, IMPACT)}'
            f'<br><span class="sub">{e(n["subject"])}</span>'
            f'<p>{e(n["body"]) or "<span class=sub>No text passed validation.</span>"}</p>'
            f'<span class="sub">{e(states.get(n["id"], "awaiting approval"))} · {e(n["id"])}</span></div>'
            for n in r["notices"])
        side += (f'<section class="panel"><div class="panel-h"><h2>Notices to consumers</h2>'
                 f'{badge("warn", "Producer approves")}</div>{items}'
                 + (f'<p class="sub">Needs a notice but has no owner: {e(", ".join(r["blocked"]))}.</p>' if r["blocked"] else "")
                 + f'<p class="sub">Approved by {e(", ".join(sorted({n["approver_team"] for n in r["notices"]})))} '
                   f'(the producer team), then handed to the messaging module. Nothing is sent from here.</p></section>')
    unknown = "".join(f"<li>{e(u)}</li>" for u in r["could_not_establish"]) or "<li>Nothing.</li>"
    side += (f'<section class="panel"><div class="panel-h"><h2>Agent summary</h2>{badge("warn", "Needs review")}</div>'
             f'<p>{e(r["summary"]) or "<span class=sub>No summary passed validation.</span>"}</p>'
             f'<h3>Could not establish</h3><ul class="clean">{unknown}</ul>'
             + "".join(f'<p class="sub">Also feeds the change risk score for {e(c["release"])} ({e(c["change"])}).</p>'
                       for c in br if c["change"]) + '</section>')

    title = f"Breaking-change check · {first['contract']} {first['to_version']}" if first else "Contract change check"
    ev = "".join(f'<li><b class="mono">{e(x["id"])}</b> {e(x["summary"])}</li>' for x in r["evidence"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · {e(r["as_of"])}</title>
<style>{CSS}{EXTRA_CSS}</style></head>
<body><main>
<header><div><div class="eyebrow">API contracts</div>
<h1>{e(title)}</h1>
<p class="sub">Contracts come from the schema registry and API specs; consumers from the service catalogue and
{k["trace_window_days"]} days of traces. Rules in code find breaking changes and their impact on each consumer; the agent
words the migration notices. Check <span class="mono">{e(r["check_id"])}</span> · as of {e(r["as_of"])} · provider
<span class="mono">{e(r["provider"])}</span>.</p></div>
<div class="badges">{badge("accent", "Synthetic schema registry")}</div></header>
<div class="grid g-4">{kpis}</div>
<div class="grid g-main"><div class="side">{main}</div><div class="side">{side}</div></div>
<section class="panel"><h2>Evidence</h2><ul class="clean">{ev}</ul></section>
<footer>Generated by Engineering Command Centre · use case 8 · synthetic data · Author: Pradeep Sahoo</footer>
</main></body></html>
"""
