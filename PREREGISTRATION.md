# PREREGISTRATION — liq-sweep-study

**Registered:** 2026-07-22, BEFORE any backtest of the real panel is run.
**Question:** Does the ICT liquidity-sweep / turtle-soup family (sweep of a resting
liquidity pool followed by reversal back inside) carry positive net-of-cost expectancy
on Kraken spot crypto, in ANY of its pre-registered variants?

This document is hashed (`artifacts/prereg_hash.txt`) and committed before results
exist. Any deviation during the study must be recorded in `DEVIATIONS.md` with rationale.

## Data

- Panel: `C:\Users\Marcus\sce_rebuild\sce_rebuild\ohlcv\` — 60 Kraken USD pairs ×
  {1h, 4h, 1d}, aggregated from the Kraken OHLCVT 1m archive (through 2026-01-01;
  HYPE via live_fallback per its manifest). Close-stamped ISO timestamps are
  normalized once to open-stamped epoch-ms integers by the loader.
- No other data source. No refreshes mid-study.
- Coins with < 5,000 bars on a given TF are excluded from that TF (recorded in the
  integrity report).

## Detector (all causal; a level exists only after its defining bar closes/confirms)

### Liquidity-pool generators (4)
1. **SWING** — most recent unswept confirmed swing_core pivot high/low
   (`pivot_len=5`, `Pivot.confirmed_at` respected; vendored byte-identical core).
2. **EQHL** — ≥2 confirmed pivots of the same kind within 0.05 × ATR14 (at the later
   pivot's confirmation); pool level = extreme of the cluster.
3. **DAYLEVEL** — previous UTC-day high/low (all TFs); prior ISO-week high/low
   (all TFs); session (NY / London / Asia, DST-aware ICE-TREY definitions)
   high/low on 1h only.
4. **RANGE** — current dealing-range extremes (external liquidity) from the most
   recent valid swing_core leg.

### Sweep event
A bar's high (low) trades strictly beyond an active level → level is SWEPT and
consumed (one-shot, ICC consume semantics). Sweeps of highs arm SHORT setups;
sweeps of lows arm LONG setups.

### Entry models (3)
- **CLOSE_BACK** — the sweep bar itself or the next bar closes back inside the
  level → enter at that close.
- **MSS** — within 5 bars after the sweep, `structure_events` (same TF) prints an
  opposing BOS/CHoCH → enter at that event bar's close.
- **TOUCH_FADE** — limit at the swept level on the bar after the sweep bar; filled
  if that bar trades through the level.

If the arming condition doesn't complete within its window, the setup expires.

### Exits (fixed, small on purpose)
- Stop: sweep extreme ± 0.25 × ATR14 buffer (beyond the extreme).
- Target: fixed RR ∈ {2.0, 3.0} from entry vs stop distance.
- Time stop: 20 bars (exit at close).
- Intrabar both-touched bar: resolved conservatively as STOP FIRST.

## Hypothesis grid

4 pools × 3 entries × 3 TFs (1h/4h/1d) × 2 RR × 2 directions = **288 cells**,
pooled cross-asset over the panel (per-coin results are evidence, not hypotheses).
m = 288 for BH-FDR regardless of how many cells are testable.
A cell with < 50 pooled trades is untestable: p = NaN, still counted in m.

## Costs

Pre-registered tsmom policy, applied per side in R at entry and exit:
- Majors (XBT, ETH, SOL, XRP, LTC, ADA, LINK, DOGE/XDG, DOT, AVAX): 31 bps one-way.
- All other pairs: 41 bps one-way.
Both gross and net R recorded per trade; ONLY NET counts toward the verdict.

## Statistical gauntlet (order fixed)

0. **Apparatus self-test** must PASS before real data enters the gauntlet:
   synthetic random-walk panel → NULL; synthetic planted-edge panel → SIGNAL.
1. Per-cell one-sided p (H0: E[net R] ≤ 0) via seeded Politis-Romano stationary
   bootstrap (n_boot = 2000) of the time-ordered pooled net-R sequence.
2. **BH-FDR** q = 0.10, m = 288.
3. **Reality check** (max-t, top_k = 10) over BH survivors.
4. **DSR** over the grid (n_trials = 288) on the best cell; PASS requires > 0.95.
5. **Purged k-fold OOS** (k = 6, embargo = 10 bars) with per-fold cell selection
   among BH survivors; PASS requires OOS bootstrap p < 0.05.

### Verdict rule
- **SIGNAL** = ≥1 cell passes BH-FDR AND reality check AND OOS p < 0.05 AND DSR > 0.95.
- **WEAK** = BH-FDR + reality check + OOS pass, but DSR ≤ 0.95.
- **NULL** = anything else.
- NULL ⇒ deploy nothing; write VERDICT.md; stop. No post-hoc grid extensions —
  a new grid means a new pre-registered study.

## Determinism

- Master seed: **20260722**. All cell seeds derive via sha256 (`_cell_seed`).
- No wall-clock, no global RNG. Two full runs must produce identical
  `run_hash` (sha256 over the trades + cells CSVs).

## Outputs

`artifacts/`: data_integrity.md, trades.csv, cells.csv, run_meta.json (with
run_hash), null progress jsonl, VERDICT.md.
