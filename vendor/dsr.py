"""Deflated Sharpe Ratio + Sharpe helpers.

VENDORED from C:\\Users\\Marcus\\tsmom-kraken-validation\\tsmom_validation_harness.py
(functions copied verbatim; module-level RNG and TSMOM-specific code removed).
DO NOT EDIT.
"""

import numpy as np
from scipy import stats

EULER = 0.5772156649015329


def sharpe(r):                                            # per-period, non-annualized
    s = r.std()
    return 0.0 if s == 0 else r.mean() / s


def ann(sr, ppy=252):
    return sr * np.sqrt(ppy)


def deflated_sharpe(best_sr, sr_var, n_trials, T, skew, kurt):
    """Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014)."""
    z = stats.norm.ppf
    sr0 = np.sqrt(max(sr_var, 1e-12)) * (
        (1 - EULER) * z(1 - 1.0 / n_trials) + EULER * z(1 - 1.0 / (n_trials * np.e))
    )
    num = (best_sr - sr0) * np.sqrt(T - 1)
    den = np.sqrt(1 - skew * best_sr + ((kurt - 1) / 4.0) * best_sr**2)
    return float(stats.norm.cdf(num / den)), float(sr0)
