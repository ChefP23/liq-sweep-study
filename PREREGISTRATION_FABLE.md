# PREREGISTRATION — fable SCE funnel-ablation gauntlet

**Registered:** 2026-07-23, before any gauntlet statistic is computed on this data.
**Question:** Does ANY gate level of the live SCE/SMC funnel (fable ablation,
depth 0 "align" → 7 "FIRE") carry positive net expectancy at any horizon,
after multiplicity control?

## Provenance & disclosure

- Data: `/root/decision_layer/ablation_result.json` (pulled 2026-07-23 to
  `fable_gauntlet_data.json`) — 333 events, 8 Kraken coins, 15m panel,
  lookback 760d (events span 2024-08 → 2025-12), produced by
  `ablation_replay.py` against the LIVE `smc_engine.evaluate_smc`.
- Returns are ATR-R units: gross = dir·(close[i+K]−close[i])/ATR14_SMA[i];
  net = gross − 0.0052·close[i]/ATR14[i] (0.52% roundtrip). Cost-heavy by
  construction (~5R per trade at 15m ATR) — that is the live engine's real
  cost reality at these horizons.
- Timestamps: reconstructed EXACTLY per event by cost-fingerprint fitting
  (unique offset per coin; `fable_map.py`; fit uniqueness enforced).
- **Disclosure:** the ablation's aggregate depth-curves were already seen
  (memory: "ALL gate levels net-negative") before this registration. This
  gauntlet is a formal multiplicity-controlled re-test with the validated
  apparatus, not a blind study. The grid below covers ALL depths × horizons —
  nothing was selected on the seen aggregates.

## Grid

- Cells: **min-depth ≥ d** (d = 0..7, funnel semantics: "reached gate d") ×
  horizon K ∈ {48, 96, 192} 15m-bars = **24 cells, m = 24** fixed.
- Directions pooled (dir is baked into the signed return, as in the ablation).
- Non-overlap: per coin per cell, events kept only if spaced ≥ K bars
  (mirrors the ablation's own `pooled_curve` stride rule).
- MIN_TRADES = 30 (set from event-count metadata; lower than the main study's
  50 because the pool is 333 events — power/realism tradeoff fixed here).

## Gauntlet (identical apparatus to liq-sweep-study, self-test already PASS)

1. Per-cell one-sided bootstrap p (H0: E[net R] ≤ 0), n_boot = 2000, seeds =
   sha256(master 20260722 : cell_id).
2. BH-FDR q = 0.10, m = 24 (untestable cells count in m).
3. Reality check (max-t, top 10) over BH survivors.
4. DSR with n_trials = 24 on best testable cell; PASS > 0.95.
5. Purged 6-fold OOS by calendar time, embargo = K bars (per-cell horizon),
   per-fold selection among BH survivors; PASS OOS p < 0.05.

Verdict rule: SIGNAL / WEAK / NULL exactly as the main study. NULL ⇒ the
funnel's gate levels carry no deployable net edge at these horizons; no
post-hoc extensions (lever-test variants, when that run finishes, would be a
new registration).

## Cross-validation gate

Before stats run, the runner MUST reproduce the ablation's own non-overlap
counts (e.g. depth≥0/K=48 → 88 kept events) from raw records + mapping. A
mismatch aborts the run.
