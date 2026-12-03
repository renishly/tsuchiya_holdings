"""Build the two benchmark tasks and their answer keys from data the agent already holds (public filings only).

Task "calc"  (shared skill: peer-multiples / valuation-combine). Financial calculation accuracy.
    One case per stored valuation snapshot of 土屋ホールディングス (1840): peers' forward P/E and EV/EBITDA, the EPS
    basis, Md, forward EBITDA, net debt, shares and price. The model must compute target multiples, target prices,
    expected returns and the combined value. The answer key is computed here by fixed formulas, so scoring is exact.

Task "judge" (individual skill: forecast-discount / Md). Forward-looking judgment.
    One case per company-year of the Md order-intake panel (the same panel the agent's mdfit uses): last year's revenue
    and operating profit, the year before, and order-intake growth this year. The model predicts the change in
    operating profit (as % of last year's revenue) and the probability that it rises. The answer key is what the
    company actually reported. Companies and years are anonymised to reduce look-ahead (the model recognising a
    company and remembering its results). A leave-one-out regression gives a code benchmark.

Writes cases/calc.json, cases/judge.json (sent to models) and cases/answers.json (never sent).
"""
from __future__ import annotations

import csv
import json
import random
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent.parent / "app"
sys.path.insert(0, str(APP / "pipeline"))

OUT = HERE / "cases"
N_CALC = 10
MISSING_EBITDA = (3, 7)   # two cases where EBITDA is deliberately withheld
SEED = 1840


def _rows():
    return [r for r in csv.DictReader(open(APP / "data" / "Baseline Metrics.csv", encoding="utf-8-sig"))
            if r["agent_status"] != "superseded"]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_calc() -> tuple[list, dict]:
    rows = _rows()
    by_date: dict[str, dict] = {}
    for r in rows:
        d = r["access_date_jst"][:10]
        by_date.setdefault(d, {}).setdefault(r["ticker"], {})[r["metric"]] = r
    latest = {}          # carry-forward values that are only written when they change (net debt, shares)
    cases, answers = [], {}
    for d in sorted(by_date):
        t = by_date[d].get("1840", {})
        for k in ("Net debt", "Shares Outstanding (ex-treasury)", "Stock Price", "EBITDA"):
            if k in t and _num(t[k]["value"]) is not None:
                latest[k] = _num(t[k]["value"])
        need = ("Target EV/EBITDA (forward, F1)", "EPS (normalised, ordinary profit, F3)", "Md (EPS)", "Md (operating profit)")
        if not all(k in t for k in need) or len(latest) < 4:
            continue
        pe = {p: _num(by_date[d][p]["P/E (forward)"]["value"]) for p in ("1419", "1873", "8999")
              if p in by_date[d] and "P/E (forward)" in by_date[d][p]}
        pe = {k: v for k, v in pe.items() if v is not None and v > 0}
        ev = dict(re.findall(r"(\d{4}) (\d+\.\d+)", t["Target EV/EBITDA (forward, F1)"]["correction_note"]))
        ev = {k: float(v) for k, v in ev.items()}
        if len(pe) < 2 or len(ev) < 2:
            continue
        ebitda = _num(t.get("EBITDA (forward, F7)", {}).get("value"))
        basis = "forward (company forecast operating profit + forward depreciation)"
        if ebitda is None:   # no company forecast that day: the last reported (trailing) EBITDA
            ebitda, basis = latest["EBITDA"], "trailing (last reported fiscal year)"
        cases.append({"date": d, "ebitda_basis": basis, "peers_forward_pe": pe, "peers_forward_ev_ebitda": ev,
                      "eps_basis_jpy": _num(t["EPS (normalised, ordinary profit, F3)"]["value"]),
                      "md_eps_jpy": _num(t["Md (EPS)"]["value"]) or 0.0,
                      "ebitda_jpy": ebitda, "md_operating_profit_jpy": _num(t["Md (operating profit)"]["value"]) or 0.0,
                      "net_debt_jpy": latest["Net debt"], "shares": latest["Shares Outstanding (ex-treasury)"],
                      "price_jpy": latest["Stock Price"], "weights": {"pe": 0.5, "ev_ebitda": 0.5}})
    # spread the cases over the history; then perturb nothing: these are the agent's real inputs
    if len(cases) > N_CALC:
        step = (len(cases) - 1) / (N_CALC - 1)
        cases = [cases[round(i * step)] for i in range(N_CALC)]
    out = []
    for i, c in enumerate(cases):
        cid = f"C{i + 1:02d}"
        if i in MISSING_EBITDA:   # tests "missing values stay missing": the EV/EBITDA price must come back null
            c["ebitda_jpy"], c["ebitda_basis"] = None, "not available"
        tpe = statistics.mean(c["peers_forward_pe"].values())
        tev = statistics.mean(c["peers_forward_ev_ebitda"].values())
        p_pe = tpe * (c["eps_basis_jpy"] - c["md_eps_jpy"])
        p_ev = ((tev * (c["ebitda_jpy"] - c["md_operating_profit_jpy"]) - c["net_debt_jpy"]) / c["shares"]
                if c["ebitda_jpy"] is not None else None)
        er_pe = p_pe / c["price_jpy"] - 1
        er_ev = p_ev / c["price_jpy"] - 1 if p_ev is not None else None
        w = {k: v for k, v in (("pe", p_pe), ("ev_ebitda", p_ev)) if v is not None}
        comb = sum(c["weights"][k] * v for k, v in w.items()) / sum(c["weights"][k] for k in w)
        answers[cid] = {"target_pe": tpe, "target_ev_ebitda": tev, "target_price_pe": p_pe, "target_price_ev_ebitda": p_ev,
                        "expected_return_pe": er_pe, "expected_return_ev_ebitda": er_ev, "combined_value": comb}
        out.append({"id": cid, **{k: v for k, v in c.items() if k != "date"}})
    return out, answers


def build_judge(seed=SEED) -> tuple[list, dict, dict]:
    import os
    os.environ.setdefault("TSUCHIYA_ROOT", str(APP))
    from lib import load_state
    import mdfit
    import universe
    st = load_state()
    F = mdfit._fundamentals()
    orders = mdfit._orders_panel(st, universe.members(st))
    obs = []
    for t, by in orders.items():
        f = F.get(t, {})
        for fy, row in by.items():
            prev = mdfit._prev_fy(fy, f)
            if not prev or fy not in f:
                continue
            rev, rev0 = f[fy].get("revenue"), f[prev].get("revenue")
            op, op0 = f[fy].get("operating_profit"), f[prev].get("operating_profit")
            if not all((rev, rev0)) or op is None or op0 is None or not 0.3 <= row["orders"] / rev <= 3.0:
                continue
            g = row.get("growth")
            if g is None and prev in by and by[prev].get("orders"):
                g = row["orders"] / by[prev]["orders"] - 1
            if g is None or abs(g) > 1.5:
                continue
            prev2 = mdfit._prev_fy(prev, f)
            op00 = f[prev2].get("operating_profit") if prev2 else None
            obs.append({"ticker": t, "fy": fy, "g": g, "rev0": rev0, "op0": op0, "op00": op00, "y": (op - op0) / rev0})
    # leave-one-out OLS benchmark: what the agent's own fitted rule would have predicted without seeing this case
    for o in obs:
        rest = [x for x in obs if x is not o]
        fit = mdfit._ols([x["g"] for x in rest], [x["y"] for x in rest])
        o["loo"] = fit["a"] + fit["b"] * o["g"]
    rnd = random.Random(seed)
    rnd.shuffle(obs)
    cases, answers, key = [], {}, {}
    for i, o in enumerate(obs):
        cid = f"J{i + 1:02d}"
        cases.append({"id": cid, "company": f"Housebuilder {chr(65 + i % 26)}{i // 26 or ''}",
                      "revenue_last_year_jpy_bn": round(o["rev0"] / 1e9, 2),
                      "operating_profit_last_year_jpy_bn": round(o["op0"] / 1e9, 2),
                      "operating_margin_last_year_pct": round(o["op0"] / o["rev0"] * 100, 2),
                      "operating_profit_two_years_ago_jpy_bn": round(o["op00"] / 1e9, 2) if o["op00"] is not None else None,
                      "order_intake_growth_this_year_pct": round(o["g"] * 100, 1)})
        answers[cid] = {"actual_change_pct_of_revenue": o["y"] * 100, "rose": o["y"] > 0, "benchmark_loo_ols_pct": o["loo"] * 100}
        key[cid] = {"ticker": o["ticker"], "fy_end": o["fy"]}
    return cases, answers, key


def main():
    OUT.mkdir(exist_ok=True)
    calc, a_calc = build_calc()
    judge, a_judge, key = build_judge()
    (OUT / "calc.json").write_text(json.dumps(calc, ensure_ascii=False, indent=2))
    (OUT / "judge.json").write_text(json.dumps(judge, ensure_ascii=False, indent=2))
    (OUT / "answers.json").write_text(json.dumps({"calc": a_calc, "judge": a_judge, "judge_identity": key}, ensure_ascii=False, indent=2))
    print(f"calc: {len(calc)} cases; judge: {len(judge)} cases")


if __name__ == "__main__":
    main()
