# VERDICT — liq-sweep-study (liquidity sweep / turtle soup)

## >>> NULL <<<

**Deploy nothing.** No pre-registered variant of the liquidity-sweep family survives the gauntlet net of costs.

## Design (pre-registered; see PREREGISTRATION.md + DEVIATIONS.md)
- 2,233,566 trades over 144 cells (all populated: 144), 60-pair Kraken OHLCVT source panel (55 coins loaded at 1h and 4h, 45 at 1d after minimum-bar exclusions), TFs 1h/4h/1d
- Costs: 31/41 bps one-way majors/alts; net R only counts
- run_hash `f9e6ccd575d85133…`, master seed 20260722, determinism: see artifacts/determinism.txt

## Gates
| gate | result |
|---|---|
| apparatus self-test (size + power, n_boot=2000) | PASS |
| BH-FDR q=0.1, m=144 | 0 survivors |
| reality check (top 10) | 0 candidates |
| DSR (best cell RANGE|MSS|1d|rr3|long) | 0.0001 FAIL (<=0.95) |
| purged 6-fold OOS | p=nan, n=0, sharpe=nan |

## Headline: best and worst cells by net expectancy (testable only)
### Top 10
| cell | n | coins | gross R | net R | drag | win% | p | BH |
|---|---|---|---|---|---|---|---|---|
| RANGE|MSS|1d|rr3|long | 79 | 30 | +0.6570 | +0.6132 | 0.0439 | 20.3% | 0.0150 | - |
| SWING|MSS|1d|rr3|long | 89 | 31 | +0.5917 | +0.5493 | 0.0424 | 18.0% | 0.0025 | - |
| RANGE|MSS|1d|rr2|long | 79 | 30 | +0.4558 | +0.4127 | 0.0431 | 29.1% | 0.0315 | - |
| SWING|MSS|1d|rr2|long | 89 | 31 | +0.4089 | +0.3672 | 0.0417 | 27.0% | 0.0095 | - |
| DAYLEVEL|MSS|1d|rr3|long | 3,022 | 45 | +0.2971 | +0.2459 | 0.0513 | 16.5% | 0.0080 | - |
| DAYLEVEL|MSS|1d|rr2|long | 3,022 | 45 | +0.2040 | +0.1531 | 0.0510 | 26.0% | 0.0355 | - |
| SWING|MSS|1d|rr2|short | 87 | 34 | +0.1521 | +0.1213 | 0.0308 | 6.9% | 0.0875 | - |
| SWING|MSS|1d|rr3|short | 87 | 34 | +0.1450 | +0.1141 | 0.0309 | 2.3% | 0.1084 | - |
| RANGE|MSS|1d|rr3|short | 78 | 29 | +0.1124 | +0.0825 | 0.0299 | 2.6% | 0.2164 | - |
| RANGE|MSS|1d|rr2|short | 78 | 29 | +0.0985 | +0.0686 | 0.0299 | 5.1% | 0.2369 | - |

### Bottom 5
| cell | n | coins | gross R | net R | drag | win% | p | BH |
|---|---|---|---|---|---|---|---|---|
| SWING|TOUCH_FADE|1h|rr2|short | 38,945 | 55 | -0.3396 | -1.4185 | 1.0789 | 20.0% | 1.0000 | - |
| EQHL|TOUCH_FADE|1h|rr3|short | 1,481 | 55 | -0.4449 | -1.4167 | 0.9718 | 10.7% | 1.0000 | - |
| SWING|TOUCH_FADE|1h|rr3|short | 38,945 | 55 | -0.3255 | -1.4044 | 1.0788 | 14.1% | 1.0000 | - |
| EQHL|TOUCH_FADE|1h|rr2|short | 1,481 | 55 | -0.4295 | -1.4012 | 0.9717 | 16.5% | 1.0000 | - |
| DAYLEVEL|TOUCH_FADE|1h|rr2|short | 140,904 | 55 | -0.3187 | -1.3951 | 1.0764 | 20.7% | 1.0000 | - |

## Aggregate structure
### by pool
| pool | trades | weighted net R |
|---|---|---|
| DAYLEVEL | 1,495,037 | -0.8529 |
| EQHL | 13,456 | -0.9476 |
| RANGE | 347,384 | -0.9500 |
| SWING | 377,389 | -0.9474 |

### by entry
| entry | trades | weighted net R |
|---|---|---|
| CLOSE_BACK | 938,099 | -0.6085 |
| MSS | 91,232 | -0.1003 |
| TOUCH_FADE | 1,203,935 | -1.1591 |

### by tf
| tf | trades | weighted net R |
|---|---|---|
| 1d | 245,671 | -0.2701 |
| 1h | 1,617,328 | -1.0484 |
| 4h | 370,267 | -0.5764 |

### by direction
| direction | trades | weighted net R |
|---|---|---|
| long | 1,123,461 | -0.8707 |
| short | 1,109,805 | -0.8985 |

### by rr
| rr | trades | weighted net R |
|---|---|---|
| 2.0 | 1,116,702 | -0.8906 |
| 3.0 | 1,116,564 | -0.8784 |

## Rule (pre-registered)
SIGNAL = BH ∧ reality-check ∧ OOS p<0.05 ∧ DSR>0.95; WEAK = all but DSR; else NULL. NULL ⇒ deploy nothing; no post-hoc grid extensions.
