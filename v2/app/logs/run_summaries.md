
## R-20261201-051256 — scheduled

- Start / end (JST): 2026-12-01T05:12:56+09:00 / 2026-12-01T05:15:09+09:00
- Iterations: 24; web requests by domain: {"www.tsuchiya.co.jp": 4, "irbank.net": 4, "www.tamahome.jp": 2, "www.nihonhouse-hd.co.jp": 3, "www.grandy.co.jp": 2, "www.stat-search.boj.or.jp": 1, "api.edinet-fsa.go.jp": 2, "www.tsuchiyahome.jp": 2, "www.boj.or.jp": 1, "www.mlit.go.jp": 1, "www.simulation.jhf.go.jp": 1, "api.gdeltproject.org": 1}

### Plan
Routine work by code; the model reviews only when an event needs judgement.
Next phase: steady; remaining: []; daily due: ['filings'].
Review events: none, so the model was not called (quiet run).
Subagent baseline: code: steady -> {"peer_inputs": {"1419": "ok", "1873": "ok"}, "metrics": {"csv": "Baseline Metrics", "saved": true, "added": 56, "changed": 0, "conflicts": 0, "total": 2617}, "filings": {"new": []}, "marketing": {"filings": {"values": 83, "gaps": ["土屋ホールディングス: 広告宣伝費 not disclosed in FY ending 2025-10-31", "土屋ホールディン
Subagent baseline: code: run P9 -> {"phase": "P9", "status": "complete"}
Model calls: 0; tokens in/out: 0/0; models: (none)

### Phases worked
- P9: complete
- P4: complete
- P5: complete

### Rows added / changed
- Securities Reports: 728 rows total; 0 written this run
- Integrated Reports: 5 rows total; 0 written this run
- Baseline Metrics: 2617 rows total; 56 written this run
- Alternative Data: 5553 rows total; 129 written this run

### Validation
{"bs_identity": {"passed": 9, "failed": 0, "not_checked": 6}, "gross_profit_identity": {"passed": 9, "failed": 0, "not_checked": 6}, "segment_sum": {"passed": 9, "failed": 0, "not_checked": 6}, "cash_rollforward": {"passed": 4, "failed": 0, "not_checked": 11}, "eps_plausibility": {"passed": 9, "failed": 0, "not_checked": 6}, "unit_scale": {"passed": 63, "failed": 0, "not_checked": 0}, "cross_document": {"passed": 129, "failed": 0, "not_checked": 0}, "cross_source": {"passed": 3, "failed": 0, "not_checked": 0}, "reextract": {"sampled": 0, "matched": 0, "mismatched": 0}}

### Pending approvals
- AR-20261129-01: model_params — Use the new M1 coefficients and method weights in the daily valuation

### Refusals and injection attempts
- none

### Notes
- none

### Next planned
steady
