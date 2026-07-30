# liq-sweep-study

A **preregistered** event study testing whether the ICT "liquidity sweep / turtle soup"
pattern — a sweep of a resting liquidity pool followed by reversal back inside — carries
positive net-of-cost expectancy on Kraken spot crypto.

## Verdict: NULL. Deploy nothing.

No preregistered variant survives the gauntlet net of costs.

| Gate | Result |
|---|---|
| Apparatus self-test (size + power, n_boot=2000) | PASS |
| Benjamini-Hochberg FDR, q=0.10, m=144 | **0 survivors** |
| Reality check (top 10 cells) | 0 candidates |
| Deflated Sharpe Ratio (best cell) | 0.0001 — FAIL (threshold 0.95) |
| Determinism (re-run → byte-identical) | PASS |

**Scale:** 2,233,566 simulated trades across 144 parameter cells (all 144 populated),
60-pair Kraken OHLCVT source panel — **55 coins actually loaded at 1h and 4h, 45 at 1d**
after the pre-registered minimum-bar exclusions, so no cell spans more than 55 coins
(see `artifacts/data_integrity.md`) — timeframes 1h/4h/1d, costs 31/41 bps one-way
majors/alts.

## Why this repo exists

The interesting part is not the answer — it is that the answer was **unfalsifiable-proof by
construction**. The failure mode in this kind of research is not bad math, it is a grid
searched until something looks good. This study was built so that could not happen:

1. **Hypotheses, thresholds, and the decision rule were written down and hashed before any
   result existed.** `PREREGISTRATION.md` is committed with its SHA in
   `artifacts/prereg_hash.txt`. The decision rule is fixed in advance:
   `SIGNAL = BH ∧ reality-check ∧ OOS p<0.05 ∧ DSR>0.95; WEAK = all but DSR; else NULL.`
2. **No post-hoc grid extensions.** Written into the preregistration as a standing
   prohibition, so a null result cannot be rescued by widening the search.
3. **Every deviation is logged.** `DEVIATIONS.md` records any departure from the registered
   protocol, with rationale, at the time it happened.
4. **The apparatus is tested before it is trusted.** A self-test injects known synthetic
   effects and confirms the pipeline recovers them at the expected rate (power) and does not
   invent them where none exist (size). A harness that cannot pass this cannot be believed
   when it reports a null.
5. **Multiple-testing is corrected, not ignored.** 144 cells means ~7 false positives at
   p<0.05 by chance alone. BH-FDR and a deflated Sharpe absorb that.
6. **Determinism is enforced.** Same config + same panel → byte-identical output, verified
   in `artifacts/determinism.txt`.

Six cells are positive in isolation at uncorrected p<0.05 — the best at +0.61R. All six die to
multiple-testing correction. That gap between "looks profitable" and "survives correction"
is the entire point of the repo.

## Structure of the loss

Aggregating all 2.23M trades shows where the family fails, which is more informative than
the headline:

| Entry style | Trades | Weighted net R |
|---|---|---|
| MSS (market-structure shift confirmation) | 91,308 | −0.10 |
| CLOSE_BACK | 938,257 | −0.61 |
| TOUCH_FADE | 1,204,001 | −1.16 |

| Timeframe | Trades | Weighted net R |
|---|---|---|
| 1d | 245,901 | −0.27 |
| 4h | 370,337 | −0.58 |
| 1h | 1,617,328 | −1.05 |

Both tables now include the 14 cells with n<50 that the gauntlet marks untestable (300
trades total), so each sums to the 2,233,566 headline. Their inclusion does not move any
weighted net R at this precision.

The pattern is monotone in both: the more confirmation required before entry and the longer
the timeframe, the smaller the loss — consistent with transaction costs dominating a real
but very small effect, not with the pattern carrying tradeable edge.

## Layout

```
PREREGISTRATION.md          hypotheses + decision rule, hashed before results
DEVIATIONS.md               protocol departures, logged as they occurred
engine.py                   deterministic event simulator
levels.py                   liquidity-pool detection (swing / range / equal H-L / day level)
sweeps.py                   sweep + reversal detection
gauntlet.py                 BH-FDR, reality check, DSR, purged k-fold OOS
run_grid.py                 grid driver over the 144 preregistered cells
make_verdict.py             renders artifacts/VERDICT.md from raw results
tests/                      7 test modules incl. apparatus size/power self-test
artifacts/                  VERDICT.md, determinism log, integrity report, prereg hash
```

## Reproducing

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m pytest        # 44 tests, incl. the apparatus size/power self-test
.venv/Scripts/python run_grid.py      # regenerates artifacts/ from the panel
.venv/Scripts/python make_verdict.py  # renders VERDICT.md
```

Verified on Python 3.14 (numpy 2.5, pandas 3.0, scipy 1.18); requires Python 3.11+.
The test suite runs without the source panel — it uses synthetic fixtures. Only
`run_grid.py` needs the real panel.

The source panel (60 Kraken USD pairs aggregated from the Kraken OHLCVT 1m archive) is not
redistributed here for licensing reasons; `PREREGISTRATION.md` documents its construction and
the loader contract. The same applies to the 8-coin 15m slice used by the separate fable
ablation gauntlet (`fable_map.py` / `fable_run.py`, preregistered in `PREREGISTRATION_FABLE.md`):
point `FABLE_DATA_DIR` at a local copy of those bars to regenerate `fable_data/ts_map.json`.
The committed `ts_map.json` is derived (record index -> timestamp), so `fable_run.py` needs no
bars. All committed artifacts are derived statistics, not vendor bars.

## Related

Part of a series of preregistered studies applying the same gauntlet to different strategy
families. Most return NULL. That is the expected outcome when the protocol is fixed in
advance, and it is the reason the few surviving results are worth anything.
