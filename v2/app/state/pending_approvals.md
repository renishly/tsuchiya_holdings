# Pending approval requests

Approve by writing `APPROVE <id>` (or `REJECT <id>`) on its own line in state/approvals.md.

## AR-20261009-01 — First write to the Google Sheet (create/refresh tabs)
- kind: sheets_first_write
- target: Sheet in env GOOGLE_SHEET_ID
- params: {"sheet": "GOOGLE_SHEET_ID (env)", "layout": {"Securities Reports": 25, "Integrated Reports": 22, "Baseline Metrics": 26, "Alternative Data": 44, "Agent Warnings": 8}}
- reason: One-time approval of the Sheet and tab layout: Securities Reports, Integrated Reports, Baseline Metrics, Alternative Data, Agent Warnings
- requested: 2026-10-09T08:13:47+09:00 (run R-20261009-080141)

## AR-20261023-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-10-23-n156"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-10-23T17:43:41+09:00 (run R-20261023-173732)

## AR-20261025-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-10-25-n156"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-10-25T06:09:33+09:00 (run R-20261025-060909)

## AR-20261030-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-10-30-n193"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-10-30T06:51:41+09:00 (run R-20261030-064418)

## AR-20261030-02 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-10-30-n253"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-10-30T07:07:11+09:00 (run R-20261030-070550)

## AR-20261030-03 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-10-30-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-10-30T07:19:14+09:00 (run R-20261030-071845)

## AR-20261101-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-11-01-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-11-01T06:51:05+09:00 (run R-20261101-065035)

## AR-20261108-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-11-08-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-11-08T07:16:09+09:00 (run R-20261108-071540)

## AR-20261115-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-11-15-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-11-15T07:43:46+09:00 (run R-20261115-074312)

## AR-20261122-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-11-22-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-11-22T08:34:46+09:00 (run R-20261122-083410)

## AR-20261129-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-11-29-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-11-29T08:58:38+09:00 (run R-20261129-085807)

## AR-20261206-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-12-06-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-12-06T09:31:46+09:00 (run R-20261206-093116)

## AR-20261213-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-12-13-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-12-13T16:44:20+09:00 (run R-20261213-164258)

## AR-20261220-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-12-20-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-12-20T06:39:46+09:00 (run R-20261220-063916)

## AR-20261227-01 — Use the new M1 coefficients and method weights in the daily valuation
- kind: model_params
- target: state/model_params.json
- params: {"version": "2026-12-27-n284"}
- reason: Research run: see reports/backtest_latest.html for the backtest, the M1 fit and the proposed weights.
- requested: 2026-12-27T07:23:20+09:00 (run R-20261227-072249)

