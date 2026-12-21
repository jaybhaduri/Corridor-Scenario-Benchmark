"""Topological fingerprint of a 60-day traffic path and the distance between two.

Fingerprint: 0-dimensional persistence diagrams of the sublevel-set filtration
(troughs) and superlevel-set filtration (peaks) of the normalised, smoothed path.
Distance: 1-Wasserstein distance (L-infinity ground metric) on each diagram, summed.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment


def persistence_0d(y: np.ndarray) -> np.ndarray:
    """Sublevel-set 0-dim persistence of a 1-D sequence (union-find, elder rule).
    The essential class is closed at max(y) so every pair is finite."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    parent = np.full(n, -1)
    birth = np.empty(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs = []
    for i in np.argsort(y, kind="stable"):
        parent[i] = i
        birth[i] = y[i]
        for j in (i - 1, i + 1):
            if 0 <= j < n and parent[j] != -1:
                ri, rj = find(i), find(j)
                if ri == rj:
                    continue
                old, young = (ri, rj) if (birth[ri], ri) < (birth[rj], rj) else (rj, ri)
                if y[i] > birth[young]:
                    pairs.append((birth[young], y[i]))
                parent[young] = old
    pairs.append((y.min(), y.max()))
    return np.array(pairs, dtype=float)


def wasserstein1(a: np.ndarray, b: np.ndarray) -> float:
    n, m = len(a), len(b)
    if n + m == 0:
        return 0.0
    c = np.zeros((n + m, n + m))
    if n and m:
        c[:n, :m] = np.maximum(np.abs(a[:, None, 0] - b[None, :, 0]),
                               np.abs(a[:, None, 1] - b[None, :, 1]))
    if n:
        c[:n, m:] = ((a[:, 1] - a[:, 0]) / 2)[:, None]
    if m:
        c[n:, :m] = ((b[:, 1] - b[:, 0]) / 2)[None, :]
    r, k = linear_sum_assignment(c)
    return float(c[r, k].sum())


def prepare(window: np.ndarray, prefix: np.ndarray, base: float, smooth: int) -> np.ndarray:
    """Divide by the pre-event baseline, then take a trailing mean of length `smooth`,
    using the last smooth-1 observed values before the window as the prefix."""
    full = np.concatenate([np.asarray(prefix, float)[-(smooth - 1):], np.asarray(window, float)])
    k = np.ones(smooth) / smooth
    sm = np.convolve(full, k, mode="valid")
    return sm / base


def simplify(diagram: np.ndarray, eps: float) -> np.ndarray:
    """Drop features with persistence below eps (noise), always keeping the essential
    pair (the last row)."""
    keep = (diagram[:, 1] - diagram[:, 0]) >= eps
    keep[-1] = True
    return diagram[keep]


class Fingerprint:
    def __init__(self, window, prefix, base, smooth, eps=0.0):
        z = prepare(window, prefix, base, smooth)
        self.sub = simplify(persistence_0d(z), eps)
        self.sup = simplify(persistence_0d(-z), eps)

    def distance(self, other: "Fingerprint") -> float:
        return wasserstein1(self.sub, other.sub) + wasserstein1(self.sup, other.sup)


def distances_to(real: Fingerprint, paths: np.ndarray, prefix, base, smooth, eps) -> np.ndarray:
    return np.array([real.distance(Fingerprint(p, prefix, base, smooth, eps)) for p in paths])


def noise_replicates(real: np.ndarray, pre_event: np.ndarray, n: int, rng) -> np.ndarray:
    """Replicates of the observed window: its centred 7-day trend times daily noise
    ratios (day / centred 7-day mean) resampled from the pre-event period. Uses no
    model and only data in the frozen snapshot."""
    import pandas as pd
    trend = pd.Series(real).rolling(7, center=True, min_periods=1).mean().to_numpy()
    pe = pd.Series(pre_event)
    ratios = (pe / pe.rolling(7, center=True, min_periods=1).mean()).dropna().to_numpy()
    ratios = ratios[np.isfinite(ratios)]
    return trend[None, :] * rng.choice(ratios, size=(n, len(real)))
