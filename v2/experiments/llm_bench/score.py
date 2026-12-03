"""Score one benchmark run against the answer key: quality, cost, speed and reliability per model × task × condition.

    python score.py results/<run_id>        (default: the newest run in results/)

Quality
  calc   share of the 7 required figures × cases that match the answer key within 0.5% (expected returns: within
         0.5 percentage points); a withheld EBITDA must come back null. Measures financial-calculation accuracy.
  judge  direction hit rate (sign of the predicted operating-profit change). Also reported: mean absolute error in
         percentage points of revenue, Brier score of prob_rise, and the same for the code benchmark (leave-one-out
         regression on order growth) and for a naive "always rise" rule. Measures forward-looking judgment.
Reliability  error rate = failed attempts ÷ attempts; retries per result; consistency across repeats.
Cost        billed USD (OpenRouter usage.cost) per successful result, including the attempts that failed; list-price
            cost alongside. Speed: seconds per successful result including failed attempts.
Writes summary.json and summary.csv next to calls.jsonl.
"""
from __future__ import annotations

import csv
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CALC_FIELDS = ["target_pe", "target_ev_ebitda", "target_price_pe", "target_price_ev_ebitda",
               "expected_return_pe", "expected_return_ev_ebitda", "combined_value"]


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def calc_ok(field, pred, true) -> bool:
    if true is None:
        return pred is None
    p = _f(pred)
    if p is None:
        return False
    if field.startswith("expected_return"):
        return abs(p - true) <= 0.005
    return abs(p - true) <= 0.005 * abs(true)


def score_calc(ans: dict, key: dict) -> dict:
    hits, by_field = [], defaultdict(list)
    for cid, truth in key.items():
        a = (ans or {}).get(cid) or {}
        for f in CALC_FIELDS:
            ok = calc_ok(f, a.get(f), truth[f])
            hits.append(ok)
            by_field[f].append(ok)
    return {"quality": sum(hits) / len(hits), "by_field": {f: sum(v) / len(v) for f, v in by_field.items()}}


def score_judge(ans: dict, key: dict) -> dict:
    dirs, errs, brier = [], [], []
    for cid, truth in key.items():
        a = (ans or {}).get(cid) or {}
        g, p = _f(a.get("change_pct_of_revenue")), _f(a.get("prob_rise"))
        y = truth["actual_change_pct_of_revenue"]
        dirs.append(g is not None and (g > 0) == truth["rose"])
        if g is not None:
            errs.append(abs(g - y))
        brier.append((min(1, max(0, p)) - truth["rose"]) ** 2 if p is not None else 1.0)
    return {"quality": sum(dirs) / len(dirs), "mae_pp": st.mean(errs) if errs else None, "brier": st.mean(brier),
            "answered": len(errs) / len(key)}


def benchmarks(key: dict) -> dict:
    loo = [v["benchmark_loo_ols_pct"] for v in key.values()]
    y = [v["actual_change_pct_of_revenue"] for v in key.values()]
    rose = [v["rose"] for v in key.values()]
    base = sum(rose) / len(rose)
    return {"code_loo_regression": {"quality": sum((l > 0) == r for l, r in zip(loo, rose)) / len(rose),
                                    "mae_pp": st.mean(abs(l - a) for l, a in zip(loo, y))},
            "always_rise": {"quality": base, "mae_pp": st.mean(abs(a) for a in y), "brier": st.mean((base - r) ** 2 for r in rose)}}


def consistency(task: str, results: list[dict]) -> float | None:
    """Share of (case, figure) answers that are the same in every repeat (calc), or the same direction (judge)."""
    if len(results) < 2:
        return None
    ids = set().union(*[set(r.keys()) for r in results])
    same = []
    for cid in ids:
        if task == "calc":
            for f in CALC_FIELDS:
                vals = [_f((r.get(cid) or {}).get(f)) for r in results]
                same.append(all(v is None for v in vals) or (None not in vals and max(vals) - min(vals) <= 0.005 * max(1, abs(vals[0]))))
        else:
            vals = [_f((r.get(cid) or {}).get("change_pct_of_revenue")) for r in results]
            same.append(None not in vals and len({v > 0 for v in vals}) == 1)
    return sum(same) / len(same)


def summarise(run: Path) -> dict:
    # 403 = the account refused the call (budget or key limit): says nothing about the model, so it is left out
    calls = [c for c in (json.loads(l) for l in open(run / "calls.jsonl", encoding="utf-8")) if c.get("status") != 403]
    meta = json.loads((run / "meta.json").read_text())
    key = json.loads((HERE / "cases" / "answers.json").read_text())
    groups = defaultdict(list)
    for c in calls:
        groups[(c["model"], c["task"], c["condition"])].append(c)
    rows = []
    for (m, t, cond), cs in sorted(groups.items()):
        ok = [c for c in cs if c["parsed"]]
        attempts, results = len(cs), len({c["repeat"] for c in cs})
        scores = [(score_calc if t == "calc" else score_judge)(c["answers"], key[t]) for c in ok]
        billed = [c.get("billed_usd") for c in cs]
        listed = [c.get("list_cost_usd") for c in cs]
        cost_total = sum(b for b in billed if b is not None) if any(b is not None for b in billed) else None
        list_total = sum(x for x in listed if x is not None) if any(x is not None for x in listed) else None
        row = {"model": m, "task": t, "condition": cond, "repeats": results, "attempts": attempts, "successes": len(ok),
               "success_rate": len(ok) / results if results else 0,
               "error_rate": 1 - len(ok) / attempts if attempts else None,
               "retries_per_result": (attempts - len(ok)) / len(ok) if ok else None,
               "quality": st.mean(s["quality"] for s in scores) if scores else 0.0,
               "quality_sd": st.pstdev([s["quality"] for s in scores]) if len(scores) > 1 else 0.0,
               "consistency": consistency(t, [c["answers"] for c in ok]),
               "prompt_tokens": st.mean(c["prompt_tokens"] or 0 for c in ok) if ok else None,
               "completion_tokens": st.mean(c["completion_tokens"] or 0 for c in ok) if ok else None,
               "reasoning_tokens": st.mean(c.get("reasoning_tokens") or 0 for c in ok) if ok else None,
               "billed_usd_per_result": cost_total / len(ok) if ok and cost_total is not None else None,
               "list_usd_per_result": list_total / len(ok) if ok and list_total is not None else None,
               "seconds_per_result": sum(c.get("seconds") or 0 for c in cs) / len(ok) if ok else None,
               "providers": sorted({c.get("provider") or "-" for c in ok}),
               "errors": sorted({f"{c.get('status')}: {c.get('error') or 'unparseable reply'}"[:120] for c in cs if not c["parsed"]})}
        if t == "calc" and scores:
            row["by_field"] = {f: st.mean(s["by_field"][f] for s in scores) for f in CALC_FIELDS}
        if t == "judge" and scores:
            row["mae_pp"] = st.mean(s["mae_pp"] for s in scores if s["mae_pp"] is not None) if any(s["mae_pp"] is not None for s in scores) else None
            row["brier"] = st.mean(s["brier"] for s in scores)
        rows.append(row)
    out = {"run": meta["run_id"], "mock": meta.get("mock"), "deny_data_collection": meta.get("deny_data_collection"),
           "rows": rows, "judge_benchmarks": benchmarks(key["judge"]), "meta": meta}
    (run / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    cols = ["model", "task", "condition", "quality", "quality_sd", "consistency", "success_rate", "error_rate", "retries_per_result",
            "prompt_tokens", "completion_tokens", "reasoning_tokens", "billed_usd_per_result", "list_usd_per_result",
            "seconds_per_result", "mae_pp", "brier"]
    with open(run / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return out


def latest(base="results") -> Path:
    runs = sorted(p for p in (HERE / base).glob("*") if (p / "calls.jsonl").exists())
    if not runs:
        raise SystemExit(f"no runs in {base}/")
    return runs[-1]


if __name__ == "__main__":
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else latest()
    s = summarise(run)
    for r in s["rows"]:
        print(f"{r['model']:42} {r['task']:5} {r['condition']:8} q={r['quality']:.2f} ok={r['successes']}/{r['repeats']} "
              f"${(r['billed_usd_per_result'] or r['list_usd_per_result'] or 0):.4f} {r['seconds_per_result'] or 0:.0f}s")
