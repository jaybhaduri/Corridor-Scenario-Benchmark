"""Baseline scenario generators, copied unchanged from the authors' earlier TimesFM evaluation
(src/corridor/models.py). The TimesFM samplers are not needed to re-score; TimesFM's
paths are in paths/.

Every generator receives the identical input: the stream's full history up to and
including conditioning day 7, and returns an (n_paths, horizon) array of daily
transit counts.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------- baselines
def jump_diffusion(history: pd.Series, cond_dates, n_paths, horizon, rng, p) -> np.ndarray:
    """Mean-reverting jump-diffusion on x = log1p(count):
        dx_t = a + b x_t + sigma e_t + J_t,  J_t ~ compound Poisson(lam; N(muJ, sdJ))."""
    x = np.log1p(history.to_numpy()[-p["fit_window_days"]:])
    dx, xl = np.diff(x), x[:-1]
    A = np.column_stack([np.ones_like(xl), xl])
    coef, *_ = np.linalg.lstsq(A, dx, rcond=None)
    resid = dx - A @ coef
    mad = 1.4826 * np.median(np.abs(resid - np.median(resid)))
    jumps = np.abs(resid - np.median(resid)) > p["jump_threshold_mad"] * max(mad, 1e-9)
    normal = resid[~jumps]
    sigma = normal.std(ddof=1) if len(normal) > 2 else resid.std(ddof=1)
    lam = jumps.mean()
    mu_j = resid[jumps].mean() if jumps.any() else 0.0
    sd_j = resid[jumps].std(ddof=1) if jumps.sum() > 1 else 0.0
    a, b = coef
    b = min(b, 0.0)           # no explosive drift
    x0 = np.log1p(history.loc[cond_dates].mean())
    out = np.empty((n_paths, horizon))
    xt = np.full(n_paths, x0)
    for t in range(horizon):
        nj = rng.poisson(lam, n_paths)
        jump = rng.normal(mu_j * nj, sd_j * np.sqrt(nj))
        xt = xt + a + b * xt + sigma * rng.standard_normal(n_paths) + jump
        out[:, t] = xt
    return np.clip(np.expm1(out), 0, None)


def block_bootstrap(history: pd.Series, cond_dates, n_paths, horizon, rng, p) -> np.ndarray:
    """Ratio block bootstrap from pre-2023 history."""
    h = history.loc[p["history_start"]:p["history_end"]]
    trail = h.rolling(p["trailing_mean_days"]).mean().shift(1)
    ratio = (h / trail).dropna().to_numpy()
    L = p["block_days"]
    starts = np.arange(len(ratio) - L + 1)
    n_blocks = int(np.ceil(horizon / L))
    level = history.loc[cond_dates].mean()
    picks = rng.choice(starts, size=(n_paths, n_blocks))
    paths = np.stack([np.concatenate([ratio[s:s + L] for s in row])[:horizon] for row in picks])
    return np.clip(level * paths, 0, None)


BASELINES = ["jump_diffusion", "block_bootstrap"]
