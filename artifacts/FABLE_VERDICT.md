# FABLE VERDICT — SCE funnel-ablation gauntlet

## >>> NULL <<<

Pre-registered re-test (PREREGISTRATION_FABLE.md) of the fable gate-depth ablation: 333 SCE events, 8 coins, 2024-08..2025-12, ATR-R net of 0.52% roundtrip.

| gate | result |
|---|---|
| BH-FDR q=0.1, m=24 | 0 survivors |
| reality check | 0 candidates |
| DSR (best depth0+|h192) | 0.0001 |
| purged OOS | p=nan n=0 |

## Cells (min-depth x horizon)

| cell | funnel stage | n | coins | gross R | net R | p | BH |
|---|---|---|---|---|---|---|---|
| depth0+|h48 | 0 align | 88 | 8 | -1.382 | -2.951 | 0.9990 | - |
| depth1+|h48 | 1 +sweep | 42 | 8 | -0.494 | -2.104 | 0.9990 | - |
| depth2+|h48 | 2 +POI | 20 | 7 | +0.214 | -1.134 | — | - |
| depth3+|h48 | 3 +flip | 20 | 7 | +0.214 | -1.134 | — | - |
| depth4+|h48 | 4 +disp | 10 | 6 | +0.696 | -0.788 | — | - |
| depth5+|h48 | 5 +stop | 10 | 6 | +0.696 | -0.788 | — | - |
| depth6+|h48 | 6 +RR | 10 | 6 | +0.696 | -0.788 | — | - |
| depth7+|h48 | 7 FIRE | 10 | 6 | +0.696 | -0.788 | — | - |
| depth0+|h96 | 0 align | 86 | 8 | -2.681 | -4.243 | 0.9990 | - |
| depth1+|h96 | 1 +sweep | 41 | 8 | -3.160 | -4.773 | 0.9980 | - |
| depth2+|h96 | 2 +POI | 19 | 7 | -1.577 | -2.918 | — | - |
| depth3+|h96 | 3 +flip | 19 | 7 | -1.577 | -2.918 | — | - |
| depth4+|h96 | 4 +disp | 10 | 6 | +1.379 | -0.105 | — | - |
| depth5+|h96 | 5 +stop | 10 | 6 | +1.379 | -0.105 | — | - |
| depth6+|h96 | 6 +RR | 10 | 6 | +1.379 | -0.105 | — | - |
| depth7+|h96 | 7 FIRE | 10 | 6 | +1.379 | -0.105 | — | - |
| depth0+|h192 | 0 align | 80 | 8 | -1.678 | -3.206 | 0.9960 | - |
| depth1+|h192 | 1 +sweep | 38 | 8 | -3.409 | -4.991 | 0.9960 | - |
| depth2+|h192 | 2 +POI | 16 | 7 | -5.384 | -6.599 | — | - |
| depth3+|h192 | 3 +flip | 16 | 7 | -5.384 | -6.599 | — | - |
| depth4+|h192 | 4 +disp | 7 | 5 | -2.102 | -3.392 | — | - |
| depth5+|h192 | 5 +stop | 7 | 5 | -2.102 | -3.392 | — | - |
| depth6+|h192 | 6 +RR | 7 | 5 | -2.102 | -3.392 | — | - |
| depth7+|h192 | 7 FIRE | 7 | 5 | -2.102 | -3.392 | — | - |

Verdict rule identical to the main study; apparatus self-test PASS (artifacts/selftest.json); NULL ⇒ the funnel's gate levels carry no deployable net edge at 12/24/48h horizons.
