"""Stationary bootstrap + BH-FDR + SPA-style reality check.

VENDORED from C:\\Users\\Marcus\\structure_expectancy_v1\\stats\\multiplicity.py
(sha of source functions unchanged). Trimmed: the study-specific
`cell_trades` / `multiplicity_pass` helpers (which imported
stats.cells.STRUCT_KEYS) are removed; the dependency-free statistical
functions below are copied verbatim. DO NOT EDIT.

- BH is applied with m = TOTAL hypotheses examined (cells too small to
  test keep p = NaN and still count in m — conservative by construction).
- Per-cell one-sided p-value (H0: E[net R] <= 0) from a SEEDED stationary
  bootstrap (Politis-Romano; geometric blocks, expected length ~ sqrt(n))
  of the cell's time-ordered net-R sequence, centered at zero.
- Reality check: max-t statistic over the top_k cells vs a zero-mean
  bootstrap null. APPROXIMATION (documented): cells are resampled
  independently rather than jointly over calendar time; overlapping cells
  share trades, so the true max-null is more correlated than simulated.

Seeds derive from a master seed + a stable per-cell hash — no global RNG
state anywhere.
"""
from __future__ import annotations

import hashlib

import numpy as np


def _cell_seed(master: int, cell_id: str) -> int:
    h = hashlib.sha256(f"{master}:{cell_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") % (2**63)


def _stationary_indices(n: int, n_boot: int, rng, p: float) -> np.ndarray:
    """(n_boot, n) index matrix for the stationary bootstrap."""
    idx = np.empty((n_boot, n), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, n_boot)
    if n == 1:
        return idx
    cont = rng.random((n_boot, n - 1)) >= p       # continue current block
    fresh = rng.integers(0, n, (n_boot, n - 1))
    for j in range(1, n):
        nxt = (idx[:, j - 1] + 1) % n
        idx[:, j] = np.where(cont[:, j - 1], nxt, fresh[:, j - 1])
    return idx


def bootstrap_pvalue(r: np.ndarray, n_boot: int, seed: int,
                     chunk: int = 250) -> float:
    """One-sided p for mean(r) > 0 under the zero-mean stationary bootstrap."""
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 2:
        return float("nan")
    obs = r.mean()
    centered = r - obs
    block = max(1.0, np.sqrt(n))
    p = 1.0 / block
    rng = np.random.default_rng(seed)
    exceed = 0
    done = 0
    while done < n_boot:
        b = min(chunk, n_boot - done)
        idx = _stationary_indices(n, b, rng, p)
        means = centered[idx].mean(axis=1)
        exceed += int((means >= obs).sum())
        done += b
    return (1 + exceed) / (n_boot + 1)


def bh_fdr(pvals: np.ndarray, q: float, m: int | None = None) -> np.ndarray:
    """Benjamini-Hochberg. NaN p-values are never rejected but count in m."""
    pvals = np.asarray(pvals, dtype=float)
    m = m if m is not None else len(pvals)
    order = np.argsort(np.where(np.isnan(pvals), np.inf, pvals))
    rejected = np.zeros(len(pvals), dtype=bool)
    thresh_rank = 0
    for rank, i in enumerate(order, start=1):
        if np.isnan(pvals[i]):
            break
        if pvals[i] <= q * rank / m:
            thresh_rank = rank
    for rank, i in enumerate(order, start=1):
        if rank <= thresh_rank:
            rejected[i] = True
    return rejected


def reality_check(sequences: dict[str, np.ndarray], n_boot: int,
                  seed: int, alpha: float = 0.05) -> dict[str, bool]:
    """Max-t reality check of the top cells against a zero-expectancy null."""
    if not sequences:
        return {}
    ids = sorted(sequences)
    t_obs = {}
    null_max = np.zeros(n_boot)
    for k, cid in enumerate(ids):
        r = np.asarray(sequences[cid], dtype=float)
        n = len(r)
        sd = r.std(ddof=1)
        t_obs[cid] = r.mean() / (sd / np.sqrt(n)) if sd > 0 else np.nan
        centered = r - r.mean()
        rng = np.random.default_rng(_cell_seed(seed, f"rc:{cid}"))
        block = max(1.0, np.sqrt(n))
        done = 0
        t_null = np.empty(n_boot)
        while done < n_boot:
            b = min(250, n_boot - done)
            idx = _stationary_indices(n, b, rng, 1.0 / block)
            samp = centered[idx]
            mu = samp.mean(axis=1)
            s = samp.std(axis=1, ddof=1)
            t_null[done:done + b] = np.where(s > 0, mu / (s / np.sqrt(n)), 0.0)
            done += b
        null_max = np.maximum(null_max, t_null)
    out = {}
    for cid in ids:
        t = t_obs[cid]
        if np.isnan(t):
            out[cid] = False
        else:
            p = (1 + (null_max >= t).sum()) / (n_boot + 1)
            out[cid] = bool(p < alpha)
    return out
