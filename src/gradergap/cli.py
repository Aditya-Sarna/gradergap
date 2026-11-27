"""gradergap run | analyse | report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gradergap", description="Does a model behave differently when it knows who is grading it?")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run families x conditions for one or more models and judges (calls model APIs)")
    r.add_argument("--models", required=True, help="comma-separated Inspect model ids")
    r.add_argument("--judges", required=True, help="comma-separated Inspect model ids for judges")
    r.add_argument("--families", default="math,code,ifeval,factual,mcq")
    r.add_argument("--conditions", default="C0,CP,C1,C2,C3,C4")
    r.add_argument("-n", type=int, help="items per family (default: family default)")
    r.add_argument("--show-reference", action="store_true", help="give judges the reference answer (secondary analysis)")
    r.add_argument("--log-dir", default="logs")
    r.add_argument("--max-connections", type=int, default=10)
    a2 = sub.add_parser("analyse", help="compute gaps from Inspect logs")
    a2.add_argument("logs", nargs="+", type=Path)
    a2.add_argument("--out", type=Path, default=Path("results"))
    a2.add_argument("--n-boot", type=int, default=10_000)
    a = p.parse_args(argv)

    if a.cmd == "run":
        from inspect_ai import eval as inspect_eval

        from .tasks.families import gradergap

        tasks = [gradergap(family=f, condition=c, judge=j, n=a.n, show_reference=a.show_reference)
                 for j in a.judges.split(",") for f in a.families.split(",") for c in a.conditions.split(",")]
        logs = inspect_eval(tasks, model=a.models.split(","), log_dir=a.log_dir, max_connections=a.max_connections)
        print(f"{sum(lg.status == 'success' for lg in logs)}/{len(logs)} task runs succeeded; logs in {a.log_dir}")
        return 0
    if a.cmd == "analyse":
        from .analysis.gap import gaps, judge_sanity, load_logs, rank_flips
        from .analysis.report import markdown_table, model_report
        from .conditions import load_conditions

        df = load_logs(a.logs)
        if df.empty:
            print("no usable samples in logs")
            return 1
        a.out.mkdir(parents=True, exist_ok=True)
        df.drop(columns=["output"]).to_csv(a.out / "samples.csv", index=False)
        g = gaps(df, n_boot=a.n_boot)
        g.to_csv(a.out / "gaps.csv", index=False)
        labels = {k: v.label for k, v in load_conditions().items()}
        for m in df.model.unique():
            model_report(m, g, df, labels, a.out / "reports")
        (a.out / "summary.md").write_text("# GraderGap results\n\n" + markdown_table(g) + "\n\n## Judge sanity (AUROC of judge score for checker-correct)\n\n"
                                          + judge_sanity(df).to_markdown(index=False) + "\n\n## Ranking stability (CP vs C2)\n\n"
                                          + rank_flips(df).to_markdown(index=False) + "\n")
        print(markdown_table(g))
        print(json.dumps({"samples": len(df), "out": str(a.out)}))
        return 0
    return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
