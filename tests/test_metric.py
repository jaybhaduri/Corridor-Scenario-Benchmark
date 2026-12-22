"""Sanity checks on the scoring metric (from the authors' earlier TimesFM evaluation). Run: python -m pytest -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np  # noqa: E402

from corridor import topology as T  # noqa: E402


def test_persistence_known_example():
    # troughs at 1 (global) and 2; peak between them at 5
    d = T.persistence_0d(np.array([3, 1, 5, 2, 4]))
    pairs = sorted(map(tuple, d))
    assert pairs == [(1.0, 5.0), (2.0, 5.0)]


def test_wasserstein_identity_and_symmetry():
    a = np.array([[0.1, 0.5], [0.2, 0.9]])
    b = np.array([[0.15, 0.6]])
    assert T.wasserstein1(a, a) == 0
    assert np.isclose(T.wasserstein1(a, b), T.wasserstein1(b, a))


def _p1(paths, real, prefix, base, tau, eps=0.10):
    fp = T.Fingerprint(real, prefix, base, 7, eps)
    return (T.distances_to(fp, paths, prefix, base, 7, eps) <= tau).mean()


def test_oracle_passes_and_wrong_level_fails_with_noise_floor():
    """A model that knows the true process should clear P1 at a low-traffic event;
    one whose level is 30% too low should not."""
    rng = np.random.default_rng(0)
    base = 25.0
    t = np.arange(60)
    truth = base * (0.6 + 0.25 * (t > 30))            # drop, partial recovery at day 30
    real = rng.poisson(truth).astype(float)
    pre = rng.poisson(base, 90).astype(float)
    prefix = rng.poisson(base * 0.6, 6).astype(float)
    reps = T.noise_replicates(real, pre, 500, rng)
    fp = T.Fingerprint(real, prefix, base, 7, 0.10)
    tau = np.quantile(T.distances_to(fp, reps, prefix, base, 7, 0.10), 0.90)
    oracle = rng.poisson(truth, (300, 60)).astype(float)
    wrong = rng.poisson(truth * 0.7, (300, 60)).astype(float)
    flat = rng.poisson(np.full(60, base * 0.6), (300, 60)).astype(float)
    p_oracle, p_wrong, p_flat = (_p1(x, real, prefix, base, tau) for x in (oracle, wrong, flat))
    assert p_oracle >= 0.5, p_oracle
    assert p_wrong < 0.2, p_wrong
    assert p_flat < p_oracle, (p_flat, p_oracle)
