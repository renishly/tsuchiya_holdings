"""Results page (script-free HTML) and PNG figures for the written report.

    python report.py results/<run_id>    (default: newest run)
Writes results/<run_id>/report.html and results/<run_id>/figures/*.png.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import optimize  # noqa: E402
import score  # noqa: E402

E = html.escape
CSS = """body{font-family:-apple-system,Segoe UI,Hiragino Sans,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;
color:#1f2328;background:#fff;line-height:1.5}h1{font-size:1.5em}h2{font-size:1.2em;margin-top:1.8em;border-bottom:1px solid #ddd}
table{border-collapse:collapse;margin:8px 0;font-size:.88em}td,th{border:1px solid #d0d7de;padding:4px 8px;text-align:right}
th{background:#f6f8fa}td:first-child,th:first-child{text-align:left}.note{color:#57606a;font-size:.9em}
.warn{background:#fff8c5;border:1px solid #d4a72c;padding:8px 12px;border-radius:6px}img{max-width:100%}"""


def short(m: str) -> str:
    return m.split("/")[-1].replace(":free", " (free)") if "/" in m else m


def fmt(v, d=3):
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.{d}f}"
    return E(str(v))


def tbl(head, rows):
    return ("<table><tr>" + "".join(f"<th>{E(h)}</th>" for h in head) + "</tr>" +
            "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


def figures(s, o, out: Path):
    out.mkdir(exist_ok=True)
    rows = [r for r in s["rows"] if r["condition"] == "skill"]
    for t, title in (("calc", "Calculation accuracy (shared skill)"), ("judge", "Judgment: direction hit rate (individual skill)")):
        rs = [r for r in rows if r["task"] == t]
        fig, ax = plt.subplots(figsize=(6.5, 3.2))
        ax.bar([short(r["model"]) for r in rs], [r["quality"] for r in rs], color="#4C78A8")
        if t == "judge":
            b = s["judge_benchmarks"]
            ax.axhline(b["always_rise"]["quality"], ls="--", c="#999", label="always 'rise'")
            ax.axhline(b["code_loo_regression"]["quality"], ls=":", c="#E45756", label="code regression")
            ax.legend(fontsize=8)
        ax.set_ylim(0, 1); ax.set_title(title, fontsize=10); ax.tick_params(axis="x", labelsize=7, rotation=20)
        fig.tight_layout(); fig.savefig(out / f"quality_{t}.png", dpi=160); plt.close(fig)
    # cost vs quality scatter
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    for r in rows:
        c = r["billed_usd_per_result"] if r["billed_usd_per_result"] is not None else (r["list_usd_per_result"] or 0)
        ax.scatter(max(c, 1e-6), r["quality"], marker="o" if r["task"] == "calc" else "s", s=40)
        ax.annotate(f"{short(r['model'])} ({r['task']})", (max(c, 1e-6), r["quality"]), fontsize=6)
    ax.set_xscale("log"); ax.set_xlabel("USD per successful result (incl. retries, log)"); ax.set_ylabel("quality")
    ax.set_title("Cost vs quality", fontsize=10); fig.tight_layout(); fig.savefig(out / "cost_quality.png", dpi=160); plt.close(fig)
    # scenario costs (stacked)
    sc = [(k, v) for k, v in o["scenarios"].items() if v.get("feasible")]
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    bottom = [0] * len(sc)
    for part, col in (("exec", "#4C78A8"), ("retry", "#F58518"), ("verify", "#54A24B"), ("risk", "#E45756")):
        vals = [v["cost_parts"][part] for _, v in sc]
        ax.bar([k.split(" ")[0] for k, _ in sc], vals, bottom=bottom, label=part, color=col)
        bottom = [b + x for b, x in zip(bottom, vals)]
    ax.set_ylabel("USD per month"); ax.legend(fontsize=8); ax.set_title("Monthly cost by scenario", fontsize=10)
    fig.tight_layout(); fig.savefig(out / "scenarios.png", dpi=160); plt.close(fig)
    # skill vs no skill (Assignment 4)
    js = {(r["model"], r["condition"]): r["quality"] for r in s["rows"] if r["task"] == "judge"}
    ms = sorted({m for m, _ in js})
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    xs = range(len(ms))
    ax.bar([x - 0.2 for x in xs], [js.get((m, "no_skill"), 0) for m in ms], 0.4, label="no skill", color="#BAB0AC")
    ax.bar([x + 0.2 for x in xs], [js.get((m, "skill"), 0) for m in ms], 0.4, label="with Md skill", color="#4C78A8")
    ax.set_xticks(list(xs)); ax.set_xticklabels([short(m) for m in ms], fontsize=7, rotation=20)
    ax.set_ylim(0, 1); ax.legend(fontsize=8); ax.set_title("Does the individual skill help? (judge task)", fontsize=10)
    fig.tight_layout(); fig.savefig(out / "skill_effect.png", dpi=160); plt.close(fig)


def build(run: Path) -> Path:
    s = score.summarise(run)
    o = optimize.run(run)
    figures(s, o, run / "figures")
    risk = json.loads((HERE / "risk.json").read_text())
    p = []
    p.append(f"<h1>Multi-LLM benchmark: run {E(s['run'])}</h1>")
    if s.get("mock"):
        p.append('<p class="warn"><b>MOCK RUN</b>: simulated answers used only to test the code. Do not use these numbers.</p>')
    p.append(f'<p class="note">Models via OpenRouter; temperature {s["meta"]["temperature"]}; {s["meta"]["repeats"]} repeats; '
             f'data_collection=deny: {s.get("deny_data_collection")}. Calc = shared skill (peer multiples + combine), 10 real '
             f'valuation snapshots of 1840. Judge = individual skill (Md), 28 anonymised company-years.</p>')
    p.append("<h2>1. Measurements (with skill)</h2>")
    head = ["model", "task", "quality", "sd", "consistency", "success", "errors/attempt", "retries/result", "tokens in",
            "tokens out", "USD/result (billed)", "USD/result (list)", "sec/result", "providers"]
    p.append(tbl(head, [[E(short(r["model"])), r["task"], fmt(r["quality"]), fmt(r["quality_sd"]), fmt(r["consistency"]),
                         fmt(r["success_rate"], 2), fmt(r["error_rate"], 2), fmt(r["retries_per_result"], 2),
                         fmt(r["prompt_tokens"], 0), fmt(r["completion_tokens"], 0), fmt(r["billed_usd_per_result"], 5),
                         fmt(r["list_usd_per_result"], 5), fmt(r["seconds_per_result"], 1), E(", ".join(r["providers"]))]
                        for r in s["rows"] if r["condition"] == "skill"]))
    p.append('<img src="figures/quality_calc.png"><img src="figures/quality_judge.png"><img src="figures/cost_quality.png">')
    p.append("<h2>2. Calculation accuracy by figure (calc)</h2>")
    p.append(tbl(["model", *score.CALC_FIELDS], [[E(short(r["model"])), *[fmt(r["by_field"][f], 2) for f in score.CALC_FIELDS]]
                                                 for r in s["rows"] if r["task"] == "calc" and r.get("by_field")]))
    b = s["judge_benchmarks"]
    p.append("<h2>3. Forward-looking judgment (judge)</h2>")
    p.append(tbl(["predictor", "condition", "direction hit rate", "MAE (pp of revenue)", "Brier"],
                 [[E(short(r["model"])), r["condition"], fmt(r["quality"]), fmt(r.get("mae_pp"), 2), fmt(r.get("brier"))]
                  for r in s["rows"] if r["task"] == "judge"] +
                 [["code: leave-one-out regression", "–", fmt(b["code_loo_regression"]["quality"]), fmt(b["code_loo_regression"]["mae_pp"], 2), "–"],
                  ["naive: always rise", "–", fmt(b["always_rise"]["quality"]), fmt(b["always_rise"]["mae_pp"], 2), fmt(b["always_rise"]["brier"])]]))
    p.append('<img src="figures/skill_effect.png">')
    p.append("<h2>4. Optimal allocation by scenario</h2>")
    p.append(f'<p class="note">Quality floors: calc ≥ {o["q_min"]["calc"]:.2f}; judge ≥ {o["q_min"]["judge"]:.3f} (the "always rise" rate). '
             "Cost = execution + retries + human verification (+ risk in E), per month.</p>")
    p.append(tbl(["scenario", "calc →", "judge →", "USD/month", "exec", "retry", "verify", "risk", "quality calc", "quality judge", "MILP = enumeration"],
                 [[E(k), E(short(v["allocation"]["calc"])), E(short(v["allocation"]["judge"])), fmt(v["monthly_cost_usd"], 2),
                   *[fmt(v["cost_parts"][x], 2) for x in ("exec", "retry", "verify", "risk")],
                   fmt(v["quality"]["calc"]), fmt(v["quality"]["judge"]), str(v["check_enumeration_equal"])]
                  if v.get("feasible") else [E(k), "infeasible", "", "", "", "", "", "", "", "", ""] for k, v in o["scenarios"].items()]))
    p.append('<img src="figures/scenarios.png">')
    p.append("<h2>5. Sensitivity (Scenario D; security constraint on)</h2>")
    for k, vals in o["sensitivity"].items():
        p.append(f"<h3>{E(k)}</h3>" + tbl(["value", "calc →", "judge →", "USD/month", "overall quality"],
                 [[fmt(v["value"], 4), *( [E(short(v["allocation"]["calc"])), E(short(v["allocation"]["judge"])), fmt(v["monthly_cost_usd"], 2),
                   fmt(v["overall_quality"])] if v["feasible"] else ["infeasible", "", "", ""])] for v in vals]))
    p.append("<h2>6. Data routes (observed) and risk inputs</h2>")
    rr = []
    for m, e in risk["models"].items():
        ob = e.get("observed", {})
        rr.append([E(short(m)), fmt(e.get("judged", {}).get("risk_score")), E(str(e.get("judged", {}).get("open_weights"))),
                   E(str(ob.get("default", {}).get("status", "not probed"))), E(str(ob.get("deny", {}).get("status", "–"))),
                   E(str(ob.get("zdr", {}).get("status", "–"))), E(str(ob.get("no_retention_route", "–"))),
                   E(", ".join(sorted({x["provider"] for x in s["meta"]["endpoints"].get(m, [])}))[:160])])
    p.append(tbl(["model", "risk score (judged)", "open weights", "default call", "deny call", "zdr call", "no-retention route", "hosts listed by OpenRouter"], rr))
    page = f"<!doctype html><html lang=en><head><meta charset=utf-8><title>LLM benchmark</title><style>{CSS}</style></head><body>{''.join(p)}</body></html>"
    (run / "report.html").write_text(page, encoding="utf-8")
    return run / "report.html"


if __name__ == "__main__":
    rd = Path(sys.argv[1]) if len(sys.argv) > 1 else score.latest()
    print(build(rd))
