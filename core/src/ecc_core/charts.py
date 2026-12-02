# Author: Pradeep Sahoo
"""One small inline-SVG line chart for use-case pages (capacity peaks; any metric against a limit).

A single series, so no legend: the panel title names it and states the unit. A dashed limit line
(capacity, an SLO) is labelled directly. Marks use the page's theme tokens, so light and dark follow
page.CSS. Point markers are drawn only for short series; every point keeps a hover target with its
exact value, and pages show the same numbers in a table.
"""
from __future__ import annotations

from html import escape

CSS = """
svg.line { width:100%; height:auto; display:block; }
svg.line text { font-family:var(--f-mono); font-size:11px; fill:var(--muted); }
svg.line text.lbl { fill:var(--ink); }
svg.line .gridl { stroke:var(--line); stroke-width:1; }
svg.line .series { fill:none; stroke:var(--accent); stroke-width:2; stroke-linejoin:round; stroke-linecap:round; }
svg.line .area { fill:var(--accent); opacity:.10; }
svg.line .limit { stroke:var(--muted); stroke-width:1.5; stroke-dasharray:5 4; }
svg.line .pt { fill:var(--surface); stroke:var(--accent); stroke-width:2; }
svg.line .pt-hit { fill:transparent; }
svg.line .pt-hit:hover + .pt, svg.line .pt.hl { fill:var(--accent); }
svg.line .marker { stroke:var(--muted); stroke-width:1; stroke-dasharray:2 3; }
"""


def _tick(v: float) -> str:
    return f"{v / 1000:g}k" if v >= 1000 else f"{v:g}"


def _nice(v: float) -> float:
    if v <= 0:
        return 1.0
    mag = 10 ** (len(str(int(v))) - 1)
    for m in (1, 1.2, 1.6, 2, 2.4, 4, 6, 8, 10):          # each splits into four round ticks
        if m * mag >= v:
            return m * mag
    return 10 * mag


def line_chart(values: list[float | None], labels: list[str], *, limit: float | None = None, limit_label: str = "",
               unit: str = "", aria: str = "", highlight: int | None = None, markers: dict[int, str] | None = None,
               width: int = 640, height: int = 220) -> str:
    """values[i] is plotted at labels[i]; None leaves a gap. highlight marks one point (e.g. the forecast)."""
    pl, pr, pt, pb = 48, 16, 14, 26
    iw, ih = width - pl - pr, height - pt - pb
    top = _nice(max([v for v in values if v is not None] + ([limit] if limit else [])) * 1.1)
    n = len(values)
    x = lambda i: pl + (iw * i / (n - 1) if n > 1 else iw / 2)        # noqa: E731
    y = lambda v: pt + ih - ih * v / top                               # noqa: E731
    out = [f'<svg class="line" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria)}">']
    for k in range(5):
        v = top * k / 4
        out.append(f'<line class="gridl" x1="{pl}" x2="{width - pr}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                   f'<text x="{pl - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{_tick(v)}</text>')
    step = max(1, n // 7)
    for i, lab in enumerate(labels):
        if i % step == 0 or (i == n - 1 and (n - 1) % step > step / 2):
            out.append(f'<text x="{x(i):.1f}" y="{height - 8}" text-anchor="middle">{escape(lab)}</text>')
    for i, lab in (markers or {}).items():
        right = x(i) > width - pr - 70
        out.append(f'<line class="marker" x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{pt}" y2="{pt + ih}"/>'
                   f'<text class="lbl" x="{x(i) + (-4 if right else 4):.1f}" y="{pt + 10}" '
                   f'text-anchor="{"end" if right else "start"}">{escape(lab)}</text>')
    segs, cur = [], []
    for i, v in enumerate(values):
        if v is None:
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append((x(i), y(v)))
    if cur:
        segs.append(cur)
    for seg in segs:
        d = " ".join(f"{'M' if j == 0 else 'L'}{a:.1f},{b:.1f}" for j, (a, b) in enumerate(seg))
        if len(seg) > 1:
            out.append(f'<path class="area" d="{d} L{seg[-1][0]:.1f},{pt + ih} L{seg[0][0]:.1f},{pt + ih} Z"/>')
        out.append(f'<path class="series" d="{d}"/>')
    if limit is not None:
        out.append(f'<line class="limit" x1="{pl}" x2="{width - pr}" y1="{y(limit):.1f}" y2="{y(limit):.1f}"/>'
                   f'<text class="lbl" x="{pl + 6}" y="{y(limit) - 6:.1f}">{escape(limit_label)}</text>')
    dots = n <= 24
    for i, v in enumerate(values):
        if v is None:
            continue
        tip = escape(f"{labels[i]}: {v:g}{unit}")
        out.append(f'<circle class="pt-hit" cx="{x(i):.1f}" cy="{y(v):.1f}" r="{10 if dots else 6}"><title>{tip}</title></circle>')
        if dots or i == highlight:
            out.append(f'<circle class="pt{" hl" if i == highlight else ""}" cx="{x(i):.1f}" cy="{y(v):.1f}" r="4">'
                       f'<title>{tip}</title></circle>')
    out.append("</svg>")
    return "".join(out)
