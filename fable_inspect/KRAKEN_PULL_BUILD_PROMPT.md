# KRAKEN_PULL_BUILD_PROMPT

Pull Kraken PUBLIC market data on the VPS, zip it, and test the pull before
it feeds the decision layer. Companion script `kraken_pull.py` implements
this; extend it. Runs on the VPS (reaches api.kraken.com).

## Boundary & standards (non-negotiable)
- PUBLIC endpoints only: AssetPairs, OHLC, Ticker, Depth. NO API keys, NO
  private/trade/balance endpoints, NO order placement. Read-only.
- Deterministic. Rate-limit every call (public tier). Deep history is NOT
  this pull — it stays on your archive-rebuild path; REST OHLC (~720 bars)
  is for live/forward candidate generation only.
- Every artifact validated before use; STOP on integrity failure.

## Phase 0 — Config (STOP)
`universe.txt`: one wsname per line (e.g. `SOL/USD`), your 61 Kraken pairs.
`--interval` in minutes (1440 D / 240 4H / 60 1H). Confirm the universe and
that every name resolves in AssetPairs before pulling. STOP.

## Phase 1 — Pull + zip
For the universe, write to `kraken_pull_<date>/`:
- `precision.json` — AssetPairs filtered to the universe (lot_decimals,
  pair_decimals, ordermin). This is the real precision table the sizer needs.
- `ohlc/<ALT>.csv` — OHLC rows per pair (time/open/high/low/close/vwap/
  volume/count).
- `pair_context.json` — per pair spread_pct + top-N bid/ask depth +
  liquidity flag (the P2 context inputs).
- `pull_meta.json` — timestamp, interval, universe size.
Zip the dir → `kraken_pull_<date>.zip`.

## Phase 2 — Test the pull (STOP)
`test_pull()` gates:
- precision covers 100% of the universe (missing → STOP; unmapped precision
  = wrong sizing).
- every pair has an OHLC file with ≥ `min_bars` rows (short history → flag).
- no per-pair pull errors; emit the thin-liquidity list for P2.
STOP on any hard error; hand back the integrity report.

## Phase 3 — Candidate generation  ⟵ YOUR ENGINE (integration point)
This pull provides OHLC + precision + context, NOT candidates. Feed the
OHLC arrays into SCE / swing_core to emit `CandidateObject`s
(`from sce import emit_candidates` or your actual interface — fill this in;
do not fabricate signals here). Then:
- `validator.gate(candidates, "candidate")` — STOP on schema failure.
- run P1/P2 reasoning prompts → triage/audit JSON.
- `orchestrator.run_pipeline(...)` with `precision_table = load_table(
  "precision.json")`, strict_precision=True.
- summarize memos (reuse the FABLE_INGEST summary stage).

## Phase 4 — Forward loop (optional)
Cron the pull at your cadence (e.g. 4H close), regenerate candidates, run the
pipeline, review + sign-off, append TAKEs to the paper ledger. No live
execution path anywhere.

## Test invocation
```
python3 kraken_pull.py --selftest                     # offline transform tests
python3 kraken_pull.py --universe universe.txt --interval 240   # real pull+zip+test
```
