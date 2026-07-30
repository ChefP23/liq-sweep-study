# Deviations from PREREGISTRATION.md

## D1 — per-TF minimum bar counts (2026-07-22, Phase 1, BEFORE any backtest)

**Original:** "Coins with < 5,000 bars on a given TF are excluded from that TF."

**Problem:** 5,000 daily bars ≈ 13.7 years; the maximum in the panel is XBT at
4,458. The single threshold excludes ALL 60 coins at 1d and 31 of 60 at 4h,
eliminating two of the three pre-registered TFs. The threshold was written with
1h bar counts in mind and not sanity-checked per TF.

**Amendment:** per-TF minimums — 1h: 5,000 · 4h: 1,500 · 1d: 365.

**Basis:** decided from bar-count availability only (data_integrity.md);
no detector output, trade, or return statistic existed at amendment time.
The git history shows this commit precedes all backtest code and results.

## D2 — grid size is 144, not 288 (2026-07-22, Phase 4 build, BEFORE real-data run)

**Original:** "4 pools × 3 entries × 3 TFs × 2 RR × 2 directions = **288 cells**"
and m = 288 for BH-FDR.

**Problem:** plain arithmetic slip — 4·3·3·2·2 = 144. The enumerated grid
(study_config.all_cells) has exactly 144 cells; there is no 288-cell design.

**Amendment:** m = 144 (the true total of pre-registered hypotheses). The
grid itself is unchanged — no cells added or removed. Caught by a
study_config assertion while building the runner, before any real-panel
backtest existed. (Using m = 288 would have been *more* conservative but
would misstate the design; the honest m is the enumerated 144.)

---

**Registered output not produced (recorded 2026-07-30).** `PREREGISTRATION.md` lists a
null-progress `.jsonl` among the study Outputs. No code in this repo writes one — only a
`.gitignore` rule for `artifacts/*.jsonl` survives. Nothing depends on it and no result
changes; recording it here rather than editing `PREREGISTRATION.md`, which is
hash-verified and must stay byte-identical to its registered form.
