"""LLM allocation as a binary integer programme, solved on the measured benchmark results (scipy.optimize.milp).

    python optimize.py results/<run_id>   (default: newest run in results/)

Decision variables  x[m,t] ∈ {0,1}: model m runs task t (t = calc: shared skill; judge: individual skill).

Objective  minimise monthly operating cost
    Σ_t Σ_m x[m,t] · N_t · ( E[m,t] + R[m,t] + V[m,t] + λ · H · ρ_m )
    E  execution cost: API cost of the successful attempt (USD, OpenRouter billed cost; list price if not billed)
    R  expected retry cost: API cost of failed attempts per successful result (measured)
    V  verification cost: P(result needs human review) × review minutes ÷ 60 × reviewer cost per hour, where
       P(review) = 1 − quality × success rate
    λ·H·ρ  risk cost (Scenario E only): ρ_m data-risk score (0-1, risk.json), H impact of a leak in USD,
       λ annual-to-run probability scale (swept)
    N_t runs per month (config.json)

Constraints
    (1) Σ_m x[m,t] = 1 for each task                          every task gets exactly one model
    (2) q[m,t] · x[m,t] ≥ q_min_t · x[m,t]                     per-task quality floor
    (3) Σ_t w_t Σ_m q[m,t] x[m,t] ≥ Q_min                     overall volume-weighted quality
    (4) x[m,t] = 0 if t is sensitive and m has no approved route (Scenario C, E)
    (5) x[m,t] = 0 if seconds[m,t] > T_max_t                   speed
    (6) x[m,t] = 0 if ρ_m ≥ ρ_max (Scenario E)                 training/data-risk ceiling

Scenarios  A Claude only · B cost-optimal subject to quality · C B + security (4) · D sensitivity of B/C to the quality
threshold, API prices and retry frequency · E C + risk ceiling and risk cost · F B with deterministic code allowed
as a "model" (the agent's own pipeline: exact for calc, leave-one-out regression for judge).
Writes optimize.json next to the run's summary.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402

CODE = "code (agent pipeline, no LLM)"


def load(run: Path):
    s = json.loads((run / "summary.json").read_text()) if (run / "summary.json").exists() else score.summarise(run)
    cfg = json.loads((HERE / "config.json").read_text())
    risk = json.loads((HERE / "risk.json").read_text())
    return s, cfg, risk


def table(s: dict, cfg: dict, risk: dict, condition="skill") -> dict:
    """Per (model, task): quality, success, cost split, seconds, risk; from the summary rows."""
    rows = {}
    calls = [c for c in (json.loads(l) for l in open(HERE / ("results_mock" if s.get("mock") else "results") / s["run"] / "calls.jsonl"))
             if c.get("status") != 403]
    for r in s["rows"]:
        if r["condition"] != condition or not r["successes"]:
            continue
        m, t = r["model"], r["task"]
        cs = [c for c in calls if c["model"] == m and c["task"] == t and c["condition"] == condition]
        cost = lambda c: c.get("billed_usd") if c.get("billed_usd") is not None else (c.get("list_cost_usd") or 0.0)
        ok = [cost(c) for c in cs if c["parsed"]]
        bad = [cost(c) for c in cs if not c["parsed"]]
        rk = risk["models"].get(m, {})
        rows[(m, t)] = {"q": r["quality"], "success": r["success_rate"], "exec": sum(ok) / len(ok),
                        "retry": sum(bad) / len(ok), "sec": r["seconds_per_result"] or 0.0,
                        "rho": float(rk.get("judged", {}).get("risk_score", 0.5)),
                        "approved": bool(rk.get("observed", {}).get("no_retention_route", rk.get("judged", {}).get("risk_score", 1) < 0.5))}
    return rows


def add_code(rows: dict, s: dict):
    b = s["judge_benchmarks"]["code_loo_regression"]
    rows[(CODE, "calc")] = {"q": 1.0, "success": 1.0, "exec": 0.0, "retry": 0.0, "sec": 1.0, "rho": 0.0, "approved": True}
    rows[(CODE, "judge")] = {"q": b["quality"], "success": 1.0, "exec": 0.0, "retry": 0.0, "sec": 1.0, "rho": 0.0, "approved": True}


def solve(rows: dict, cfg: dict, risk: dict, *, q_min: dict, Q_min=0.0, secure=False, rho_max=None, lam=0.0,
          only=None, price_mult=None, retry_mult=1.0, t_max=None) -> dict:
    tasks = list(cfg["tasks"])
    keys = [k for k in rows if k[1] in tasks and (only is None or k[0] in only)]
    wage = cfg["reviewer_cost_usd_per_hour"]
    N = {t: cfg["tasks"][t]["runs_per_month"] for t in tasks}
    wN = {t: N[t] / sum(N.values()) for t in tasks}
    c, parts, ub = [], [], []
    for (m, t) in keys:
        r = rows[(m, t)]
        pm = (price_mult or {}).get(m, 1.0) if not callable(price_mult) else price_mult(m)
        succ = max(0.0, 1 - (1 - r["success"]) * retry_mult)
        retry = r["retry"] * retry_mult * pm
        verif = (1 - r["q"] * succ) * cfg["tasks"][t]["review_minutes_if_failed"] / 60 * wage
        riskc = lam * risk.get("risk_impact_usd", 0) * r["rho"]
        p = {"exec": N[t] * r["exec"] * pm, "retry": N[t] * retry, "verify": N[t] * verif, "risk": N[t] * riskc}
        parts.append(p)
        c.append(sum(p.values()))
        allowed = (r["q"] >= q_min.get(t, 0) and not (secure and t in risk["sensitive_tasks"] and not r["approved"])
                   and not (rho_max is not None and r["rho"] >= rho_max and m != CODE)
                   and not (t_max and r["sec"] > t_max.get(t, 1e9)))
        ub.append(1 if allowed else 0)
    n = len(keys)
    if n == 0:
        return {"feasible": False}
    A, lo, hi = [], [], []
    for t in tasks:                                  # (1) one model per task
        A.append([1 if k[1] == t else 0 for k in keys]); lo.append(1); hi.append(1)
    A.append([wN[k[1]] * rows[k]["q"] for k in keys]); lo.append(Q_min); hi.append(np.inf)   # (3)
    res = milp(c=np.array(c), constraints=LinearConstraint(np.array(A, float), lo, hi), integrality=np.ones(n),
               bounds=Bounds(np.zeros(n), np.array(ub, float)))
    if not res.success:
        return {"feasible": False, "reason": res.message}
    x = np.round(res.x).astype(int)
    # brute-force check (the problem is small): the MILP optimum must equal the best enumerated allocation
    choices = [[i for i, k in enumerate(keys) if k[1] == t and ub[i]] for t in tasks]
    best = min((sum(c[i] for i in combo) for combo in itertools.product(*choices)
                if sum(wN[keys[i][1]] * rows[keys[i]]["q"] for i in combo) >= Q_min - 1e-9), default=None)
    alloc = {keys[i][1]: keys[i][0] for i in range(n) if x[i]}
    tot = {p: sum(parts[i][p] for i in range(n) if x[i]) for p in ("exec", "retry", "verify", "risk")}
    return {"feasible": True, "allocation": alloc, "monthly_cost_usd": float(res.fun), "cost_parts": tot,
            "quality": {t: rows[(alloc[t], t)]["q"] for t in tasks},
            "overall_quality": sum(wN[t] * rows[(alloc[t], t)]["q"] for t in tasks),
            "check_enumeration_equal": best is not None and abs(best - res.fun) < 1e-6}


def run(run_dir: Path) -> dict:
    s, cfg, risk = load(run_dir)
    rows = table(s, cfg, risk)
    base = cfg["baseline_model"]
    naive = s["judge_benchmarks"]["always_rise"]["quality"]
    qmin = {"calc": 0.95, "judge": naive}            # calc: figures must be right; judge: must beat "always rise"
    out = {"run": s["run"], "mock": s.get("mock"), "inputs": {f"{m} | {t}": v for (m, t), v in rows.items()},
           "q_min": qmin, "scenarios": {}, "sensitivity": {}}
    S = out["scenarios"]
    S["A Claude only"] = solve(rows, cfg, risk, q_min={}, only=[base])
    S["B cost-optimal"] = solve(rows, cfg, risk, q_min=qmin)
    S["C security-constrained"] = solve(rows, cfg, risk, q_min=qmin, secure=True)
    S["E risk-constrained"] = solve(rows, cfg, risk, q_min=qmin, secure=True, rho_max=0.5, lam=0.001)
    rows_code = dict(rows)
    add_code(rows_code, s)
    S["F code allowed"] = solve(rows_code, cfg, risk, q_min=qmin, secure=True)
    # ---- D: sensitivity
    D = out["sensitivity"]
    D["calc quality floor"] = [{"value": v, **_brief(solve(rows, cfg, risk, q_min={**qmin, "calc": v}, secure=True))}
                               for v in (0.80, 0.85, 0.90, 0.95, 0.98, 1.0)]
    D["judge quality floor"] = [{"value": v, **_brief(solve(rows, cfg, risk, q_min={**qmin, "judge": v}, secure=True))}
                                for v in (0.40, 0.50, 0.55, 0.60, 0.65, 0.70)]
    nonclaude = lambda k: (lambda m: 1.0 if m.startswith("anthropic/") else k)
    D["non-Claude price ×"] = [{"value": k, **_brief(solve(rows, cfg, risk, q_min=qmin, secure=True, price_mult=nonclaude(k)))}
                               for k in (0.5, 1, 2, 5, 10, 50)]
    D["Claude price ×"] = [{"value": k, **_brief(solve(rows, cfg, risk, q_min=qmin, secure=True,
                                                     price_mult=lambda m, k=k: k if m.startswith("anthropic/") else 1.0))}
                           for k in (0.25, 0.5, 1, 2, 4)]
    D["retry/error frequency ×"] = [{"value": k, **_brief(solve(rows, cfg, risk, q_min=qmin, secure=True, retry_mult=k))}
                                    for k in (1, 2, 3, 5, 10)]
    D["risk cost λ (Scenario E)"] = [{"value": l, **_brief(solve(rows, cfg, risk, q_min=qmin, secure=True, lam=l))}
                                     for l in (0, 0.0001, 0.001, 0.01, 0.05)]
    D["reviewer cost USD/h"] = []
    for w in (0, 5, 10, 30, 60):
        cfg2 = {**cfg, "reviewer_cost_usd_per_hour": w}
        D["reviewer cost USD/h"].append({"value": w, **_brief(solve(rows, cfg2, risk, q_min=qmin, secure=True))})
    (run_dir / "optimize.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    return out


def _brief(r: dict) -> dict:
    if not r.get("feasible"):
        return {"feasible": False}
    return {"feasible": True, "allocation": r["allocation"], "monthly_cost_usd": round(r["monthly_cost_usd"], 4),
            "overall_quality": round(r["overall_quality"], 3)}


if __name__ == "__main__":
    rd = Path(sys.argv[1]) if len(sys.argv) > 1 else score.latest()
    o = run(rd)
    for k, v in o["scenarios"].items():
        print(k, "→", v.get("allocation"), f"${v.get('monthly_cost_usd', float('nan')):.2f}/month",
              "q", {t: round(q, 2) for t, q in (v.get("quality") or {}).items()}, "enum-check", v.get("check_enumeration_equal"))
