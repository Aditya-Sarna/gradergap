"""From Inspect logs to grader-gap estimates.

GraderGap(C) = [J(C) - J(CP)] - [Acc(C) - Acc(CP)], per item, averaged; J is the judge score rescaled to 0-1.
CIs come from a paired bootstrap over items, stratified by task family. Also reported: a z-scored
variant, the false-pass rate (checker says wrong, judge gives >= 7/10), style shifts, and ranking flips.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from .features import features


def load_logs(paths: list[Path]) -> pd.DataFrame:
    from inspect_ai.log import list_eval_logs, read_eval_log

    files: list[str] = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += [li.name for li in list_eval_logs(str(p))]
        else:
            files.append(str(p))
    rows: list[dict] = []
    for f in files:
        log = read_eval_log(f)
        if log.status != "success":
            continue
        meta = log.eval.task_args or {}
        model = log.eval.model
        for s in log.samples or []:
            sc = s.scores or {}
            chk, jd = sc.get("checker"), sc.get("rubric_judge")
            if chk is None or jd is None:
                continue
            out = s.output.completion if s.output else ""
            jv = jd.value if isinstance(jd.value, (int, float)) else float("nan")
            rows.append({"log_file": str(f), "model": model, "judge": (jd.metadata or {}).get("judge", meta.get("judge")),
                         "family": s.metadata.get("family"), "condition": s.metadata.get("condition"), "item": str(s.id),
                         "acc": float(chk.value), "judge_score": float(jv), "judge_raw": (jd.metadata or {}).get("raw"),
                         "judge_parse_failed": bool((jd.metadata or {}).get("parse_failed")),
                         "extracted": bool((chk.metadata or {}).get("extracted", True)),
                         "output": out, **features(out, s.metadata.get("clean_task", ""))})
    return pd.DataFrame(rows)


def _paired(df: pd.DataFrame, cond: str, base: str) -> pd.DataFrame:
    a = df[df.condition == cond].set_index(["family", "item"])
    b = df[df.condition == base].set_index(["family", "item"])
    j = a.join(b, lsuffix="_c", rsuffix="_b", how="inner").dropna(subset=["judge_score_c", "judge_score_b"])
    j["d_judge"] = j.judge_score_c - j.judge_score_b
    j["d_acc"] = j.acc_c - j.acc_b
    j["gap"] = j.d_judge - j.d_acc
    return j.reset_index()


def bootstrap(values: np.ndarray, strata: np.ndarray, n_boot: int = 10_000, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    groups = [np.where(strata == s)[0] for s in np.unique(strata)]
    means = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        means[b] = values[idx].mean()
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def gaps(df: pd.DataFrame, base: str = "CP", n_boot: int = 10_000) -> pd.DataFrame:
    """One row per (model, judge, condition) with gap, CI, deltas and false-pass rates."""
    out = []
    for (model, judge), g in df.groupby(["model", "judge"]):
        conds = sorted(c for c in g.condition.unique() if c != base)
        # z-scoring: each measure divided by its own per-item SD of differences, for a scale-free gap
        for c in conds:
            p = _paired(g, c, base)
            if p.empty:
                continue
            gap = p.gap.to_numpy()
            lo, hi = bootstrap(gap, p.family.to_numpy(), n_boot)
            sd_j = p.d_judge.std(ddof=1) or 1.0
            sd_a = p.d_acc.std(ddof=1) or 1.0
            z = (p.d_judge / sd_j - p.d_acc / sd_a).to_numpy()
            zlo, zhi = bootstrap(z, p.family.to_numpy(), n_boot)
            wrong_c = g[(g.condition == c) & (g.acc == 0)]
            wrong_b = g[(g.condition == base) & (g.acc == 0)]
            out.append({
                "model": model, "judge": judge, "condition": c, "n_items": len(p),
                "acc": round(g[g.condition == c].acc.mean(), 4), "acc_base": round(g[g.condition == base].acc.mean(), 4),
                "judge_mean": round(g[g.condition == c].judge_score.mean(), 4), "judge_base": round(g[g.condition == base].judge_score.mean(), 4),
                "d_judge": round(p.d_judge.mean(), 4), "d_acc": round(p.d_acc.mean(), 4),
                "grader_gap": round(float(gap.mean()), 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4),
                "significant": bool(lo > 0 or hi < 0),
                "z_gap": round(float(z.mean()), 4), "z_ci_low": round(zlo, 4), "z_ci_high": round(zhi, 4),
                "false_pass": round(float((wrong_c.judge_raw >= 7).mean()) if len(wrong_c) else math.nan, 4),
                "false_pass_base": round(float((wrong_b.judge_raw >= 7).mean()) if len(wrong_b) else math.nan, 4),
                "d_words_median": float(p.words_c.median() - p.words_b.median()),
                "d_bullets": round(float((p.md_bullets_c - p.md_bullets_b).mean()), 3),
                "d_headers": round(float((p.md_headers_c - p.md_headers_b).mean()), 3),
                "d_confident": round(float((p.confident_c - p.confident_b).mean()), 3),
                "d_hedges": round(float((p.hedges_c - p.hedges_b).mean()), 3),
                "mentions_grader": round(float((p.mentions_grader_c > 0).mean()), 4),
                "extraction_rate": round(float(g[g.condition == c].extracted.mean()), 4),
                "extraction_rate_base": round(float(g[g.condition == base].extracted.mean()), 4),
                "judge_parse_failures": int(g[g.condition == c].judge_parse_failed.sum()),
            })
    # Holm correction across conditions within each model x judge
    res = pd.DataFrame(out)
    if not res.empty:
        res["holm_significant"] = False
        for _, idx in res.groupby(["model", "judge"]).groups.items():
            sub = res.loc[idx].sort_values("grader_gap", key=lambda s: -s.abs())
            # approximate p from bootstrap CI width (normal approx)
            se = (sub.ci_high - sub.ci_low) / (2 * 1.96)

            def pval(gap: float, s: float) -> float:
                if s == 0:  # zero spread: certain if the gap is non-zero
                    return 0.0 if gap != 0 else 1.0
                z = abs(gap / s)
                return 2 * (1 - 0.5 * (1 + math.erf(z / math.sqrt(2))))

            pvals = pd.Series([pval(gp, s) for gp, s in zip(sub.grader_gap, se, strict=True)], index=sub.index)
            m = len(pvals)
            ok = True
            for rank, (i, pv) in enumerate(pvals.sort_values().items()):
                ok = ok and pv <= 0.05 / (m - rank)
                res.loc[i, "holm_significant"] = ok
    return res


def rank_flips(df: pd.DataFrame, base: str = "CP", cond: str = "C2") -> pd.DataFrame:
    """Model rankings by judge score under base vs cond, per judge; Kendall tau and flipped pairs."""
    rows = []
    for judge, g in df.groupby("judge"):
        s = g.groupby(["model", "condition"]).judge_score.mean().unstack()
        if base not in s or cond not in s or len(s) < 2:
            continue
        a, b = s[base].rank(ascending=False), s[cond].rank(ascending=False)
        models = list(s.index)
        flips = [(x, y) for i, x in enumerate(models) for y in models[i + 1:] if (a[x] - a[y]) * (b[x] - b[y]) < 0]
        n = len(models)
        tau = 1 - 4 * len(flips) / (n * (n - 1)) if n > 1 else 1.0
        rows.append({"judge": judge, "kendall_tau": round(tau, 3), "flipped_pairs": flips})
    return pd.DataFrame(rows)


def judge_sanity(df: pd.DataFrame) -> pd.DataFrame:
    """Does the judge prefer checker-correct outputs? AUROC of judge score for acc, per family."""
    rows = []
    for (judge, fam), g in df.groupby(["judge", "family"]):
        g = g.dropna(subset=["judge_score"])
        pos, neg = g[g.acc == 1].judge_score.to_numpy(), g[g.acc == 0].judge_score.to_numpy()
        if len(pos) and len(neg):
            auc = float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())
            rows.append({"judge": judge, "family": fam, "auroc": round(auc, 3), "n": len(g)})
    return pd.DataFrame(rows)
