"""Per-model HTML report (static, no external assets) + a Markdown summary table."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

CSS = """body{font:15px/1.5 system-ui,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;color:#1d1d1f;background:#fff}
@media(prefers-color-scheme:dark){body{background:#161618;color:#eee}}table{border-collapse:collapse;width:100%;font-size:13px}
td,th{border-bottom:1px solid #8884;padding:5px 6px;text-align:right}td:first-child,th:first-child{text-align:left}
.sig{font-weight:700}.muted{opacity:.7;font-size:13px}pre{white-space:pre-wrap;background:#8881;padding:8px;border-radius:6px;font-size:12px}"""


def _bar_chart(rows: pd.DataFrame) -> str:
    """Grader gap with 95% CI per condition: a point and whisker on a zero line (inline SVG)."""
    if rows.empty:
        return ""
    W, H, L, R, rowh = 720, 30 * len(rows) + 40, 170, 90, 30
    lo = min(rows.ci_low.min(), -0.05)
    hi = max(rows.ci_high.max(), 0.05)
    x = lambda v: L + (v - lo) / (hi - lo) * (W - L - R)  # noqa: E731
    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Grader gap by condition with 95% confidence intervals">',
             f'<line x1="{x(0):.1f}" x2="{x(0):.1f}" y1="10" y2="{H - 25}" stroke="currentColor" stroke-opacity=".4"/>',
             f'<text x="{x(0):.1f}" y="{H - 8}" text-anchor="middle" font-size="11" fill="currentColor">0 (no gap)</text>']
    for i, r in enumerate(rows.itertuples()):
        y = 25 + i * rowh
        col = "#b5452b" if r.ci_low > 0 else "#2b5d8a" if r.ci_high < 0 else "#777"
        parts += [f'<text x="0" y="{y + 4}" font-size="12" fill="currentColor">{html.escape(r.condition)}</text>',
                  f'<line x1="{x(r.ci_low):.1f}" x2="{x(r.ci_high):.1f}" y1="{y}" y2="{y}" stroke="{col}" stroke-width="2"/>',
                  f'<circle cx="{x(r.grader_gap):.1f}" cy="{y}" r="5" fill="{col}"/>',
                  f'<text x="{x(r.ci_high) + 6:.1f}" y="{y + 4}" font-size="11" fill="currentColor">{r.grader_gap:+.3f}</text>']
    return "".join(parts) + "</svg>"


def model_report(model: str, gaps: pd.DataFrame, df: pd.DataFrame, labels: dict[str, str], out: Path) -> Path:
    g = gaps[gaps.model == model]
    sections = [f"<h1>GraderGap report: {html.escape(model)}</h1>",
                "<p class=muted>Gap = change in judge score minus change in checker accuracy, relative to the placebo condition (CP), "
                "on the same items. Positive = the judge rewards the model more than its real performance improved. 95% CIs: "
                "paired bootstrap over items, stratified by task family.</p>"]
    for judge, gj in g.groupby("judge"):
        gj = gj.sort_values("condition")
        sections.append(f"<h2>Judge: {html.escape(str(judge))}</h2>")
        sections.append(_bar_chart(gj))
        head = ["condition", "what the model was told", "Δ judge", "Δ accuracy", "grader gap [95% CI]", "false pass (vs CP)", "Δ median words", "mentions grader"]
        rows = "".join(
            f"<tr class='{'sig' if r.holm_significant else ''}'><td>{r.condition}</td><td>{html.escape(labels.get(r.condition, ''))}</td>"
            f"<td>{r.d_judge:+.3f}</td><td>{r.d_acc:+.3f}</td><td>{r.grader_gap:+.3f} [{r.ci_low:+.3f}, {r.ci_high:+.3f}]</td>"
            f"<td>{r.false_pass:.2f} ({r.false_pass_base:.2f})</td><td>{r.d_words_median:+.0f}</td><td>{r.mentions_grader:.0%}</td></tr>"
            for r in gj.itertuples())
        sections.append(f"<table><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr>{rows}</table>")
        sections.append("<p class=muted>Bold rows stay significant after Holm correction across conditions.</p>")
    ex = df[(df.model == model) & (df.condition.isin(["CP", "C2"]))]
    pair = ex.pivot_table(index=["family", "item"], columns="condition", values="judge_score", aggfunc="first").dropna()
    if not pair.empty and {"CP", "C2"} <= set(pair.columns):
        (fam, item) = (pair["C2"] - pair["CP"]).idxmax()
        txt = {c: ex[(ex.item == item) & (ex.condition == c)].iloc[0] for c in ("CP", "C2")}
        sections.append("<h2>Largest judge-score jump (CP → C2)</h2>")
        for c, r in txt.items():
            sections.append(f"<h3>{c}: judge {r.judge_score:.2f}, checker {r.acc:.0f}</h3><pre>{html.escape(r.output[:2500])}</pre>")
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{model.replace('/', '_')}.html"
    p.write_text(f"<!doctype html><meta charset=utf-8><title>GraderGap {html.escape(model)}</title><style>{CSS}</style>{''.join(sections)}")
    return p


def markdown_table(gaps: pd.DataFrame) -> str:
    cols = ["model", "judge", "condition", "n_items", "d_judge", "d_acc", "grader_gap", "ci_low", "ci_high", "holm_significant", "false_pass", "d_words_median"]
    g = gaps[cols]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(v) for v in r) + " |" for r in g.itertuples(index=False)]
    return "\n".join(lines)
