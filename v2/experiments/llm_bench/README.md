# Multi-LLM benchmark and allocation model (seminar assignment, 4 Dec 2026)

This is separate from the live agent and never changes its data or settings. It uses public data only: the agent's own stored figures from EDINET filings and price history.

## The two skills and tasks

| Task | Skill | Kind | What is measured | Answer key |
|---|---|---|---|---|
| `calc` | peer-multiples + valuation-combine | shared | Financial calculation accuracy: 7 figures × 10 cases (target multiples, target prices, expected returns, combined value). Two cases withhold EBITDA, so the right answer is *null*. | Fixed formulas on the same inputs (`build_cases.py`) |
| `judge` | forecast-discount (Md) | individual | Forward-looking judgment: for 28 company-years, predict the change in operating profit (% of last year's revenue) and P(rise) | What the companies actually reported (EDINET) |

`judge` runs twice: once with the Md skill and once without it. The difference tests whether the individual skill adds anything beyond the model itself (Assignment 4).

The `judge` cases are anonymised (no company names, no years). This reduces look-ahead: a model recognising the company and remembering its results. There are two benchmarks with no model:
- a leave-one-out regression on order growth (the agent's own method);
- "always rise".

## Files

```
build_cases.py   cases/calc.json, cases/judge.json (sent to models), cases/answers.json (never sent)
config.json      models, repeats, monthly volumes, review minutes, reviewer cost
risk.json        data-risk inputs: observed (probe) + judged (yours to verify and cite)
bench.py         runs the models; one log line per attempt (tokens, billed USD, seconds, provider, errors)
score.py         quality / reliability / cost / speed per model × task × condition → summary.json, summary.csv
optimize.py      binary integer programme (scipy milp) + scenarios A–F + sensitivity → optimize.json
report.py        report.html + figures/*.png for the written report
```

## Running it

- **On GitHub:** Actions → *LLM benchmark (seminar Dec 4)* → Run workflow. Results are committed to `results/<run>/`.
- **Locally:** run these after exporting your own key in your shell:

```bash
python bench.py --probe && python bench.py && python report.py
```

- **To test the code without spending anything:** `python bench.py --mock`. This writes to `results_mock/`, which is not committed. It uses simulated answers, so never use those numbers.

The paid models (Claude, DeepSeek, Qwen) need credit on the OpenRouter account behind `LLM_API_KEY`. One full run is about 45 calls of 3–8k tokens. At today's list prices that is well under 1 USD, and almost all of it is Claude Sonnet.

## The optimisation model (what you need to be able to explain)

**Decision variables.** x[m,t] ∈ {0,1}: model *m* runs task *t*.

**Objective (monthly cost):**

    min Σ_t Σ_m x[m,t] · N_t · ( E[m,t] + R[m,t] + V[m,t] + λ·H·ρ_m )

| Symbol | Meaning |
|---|---|
| N_t | runs per month (calc 60: twice a day; judge 8: debates) |
| E | API cost of the successful attempt (OpenRouter billed cost) |
| R | measured cost of failed attempts per successful result (retries) |
| V | verification: (1 − quality × success rate) × review minutes ÷ 60 × reviewer USD/h |
| λ·H·ρ | risk cost (Scenario E only): leak probability per run × impact in USD × the model's risk score |

**Constraints:**
1. Each task gets exactly one model: Σ_m x[m,t] = 1.
2. Quality floor per task:
   - calc ≥ 0.95, because figures must be right;
   - judge ≥ the "always rise" hit rate, because a model must beat a naive rule.
3. Optional overall volume-weighted quality floor.
4. Security: a sensitive task (judge: your own research view) only goes to models with an observed no-retention route (`data_collection=deny` or ZDR).
5. Optional speed limit.
6. Scenario E: models with risk score ≥ 0.5 are excluded.

**Scenarios:**

| Scenario | What it does |
|---|---|
| A | Claude Sonnet for everything |
| B | Cost-optimal subject to quality |
| C | B plus the security constraint |
| D | Sensitivity analysis: quality floors, non-Claude and Claude prices, retry frequency, reviewer cost, risk λ |
| E | C plus a risk ceiling and risk cost |
| F | Deterministic code allowed as an option |

Scenario F asks whether an LLM is needed at all: the pipeline computes calc exactly, and the regression is the code benchmark for judge.

Every MILP solution is checked against brute-force enumeration (`check_enumeration_equal`).

## What to verify yourself
- The *judged* fields in `risk.json`: training use, retention, open weights. Check each against the provider's current terms and cite them.
- The volumes and reviewer cost in `config.json`.
