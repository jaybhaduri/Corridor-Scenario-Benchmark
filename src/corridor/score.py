"""Thresholds, criteria and verdict. The logic is the authors' earlier TimesFM evaluation's frozen scorer
(pipeline.calibrate / pipeline.score), generalised so any model in paths/ can be the primary."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data as D
from . import topology as T
from .common import PATHS_DIR, ROOT, all_runs, event_window, seed_for


def window_inputs(cfg, s: pd.Series, onset: str, event_id: str):
    w = event_window(cfg, event_id, onset)
    smooth = cfg["topology"]["smooth_days"]
    history = s.loc[:w.conditioning_end]
    prefix = history.to_numpy()[-(smooth - 1):]
    base = float(s.loc[w.baseline_dates].mean())
    real = s.loc[w.forecast_dates].to_numpy()
    return w, history, prefix, base, real


def restoration_day(window, prefix, base, cfg) -> int:
    """Days until the 7-day trailing mean regains 80% of the pre-event mean; 61 = not within 60."""
    z = T.prepare(window, prefix, base, cfg["topology"]["smooth_days"])
    hit = np.nonzero(z >= cfg["criteria"]["S1_restore_fraction"])[0]
    return int(hit[0] + 1) if len(hit) else len(window) + 1


def calibrate(cfg, streams) -> dict:
    """tau from E0 only, plus a per-run noise floor. No model involved."""
    e0 = next(e for e in cfg["events"] if e["role"] == "calibration")
    tp = cfg["topology"]
    smooth, frac, eps = tp["smooth_days"], tp["tau_fraction"], tp["persistence_eps"]
    out = {"event": e0["id"], "onset": e0["onset"], "tau_fraction": frac, "streams": {}}
    for name in cfg["streams"]:
        s = D.stream(cfg, streams, name)
        w, _, prefix, base, real = window_inputs(cfg, s, e0["onset"], e0["id"])
        pre_dates = pd.date_range(w.onset - pd.Timedelta(days=w.horizon_days), w.onset - pd.Timedelta(days=1))
        pre = s.loc[pre_dates].to_numpy()
        pre_prefix = s.loc[:pre_dates[0] - pd.Timedelta(days=1)].to_numpy()[-(smooth - 1):]
        d = T.Fingerprint(real, prefix, base, smooth, eps).distance(T.Fingerprint(pre, pre_prefix, base, smooth, eps))
        out["streams"][name] = {"baseline_mean": base, "d_real_vs_pre": d, "tau": frac * d}
    out["runs"] = {}
    for run in all_runs(cfg):
        s = D.stream(cfg, streams, run["stream"])
        w, _, prefix, base, real = window_inputs(cfg, s, run["onset"], run["event"])
        rng = np.random.default_rng(seed_for(cfg, run["run_id"], "noise_floor"))
        reps = T.noise_replicates(real, s.loc[w.baseline_dates].to_numpy(), tp["noise_floor_replicates"], rng)
        real_fp = T.Fingerprint(real, prefix, base, smooth, eps)
        floor = float(np.quantile(T.distances_to(real_fp, reps, prefix, base, smooth, eps), tp["noise_floor_quantile"]))
        tau_e0 = out["streams"][run["stream"]]["tau"]
        out["runs"][run["run_id"]] = {"tau_E0": tau_e0, "noise_floor": floor, "tau": max(tau_e0, floor)}
    return out


def score_model(cfg, real, prefix, base, tau, paths) -> dict:
    c = cfg["criteria"]
    smooth, eps = cfg["topology"]["smooth_days"], cfg["topology"]["persistence_eps"]
    real_fp = T.Fingerprint(real, prefix, base, smooth, eps)
    d = T.distances_to(real_fp, paths, prefix, base, smooth, eps)
    band_lo, band_hi = np.quantile(paths, c["P2_band"], axis=0)
    rest = np.array([restoration_day(x, prefix, base, cfg) for x in paths])
    r_lo, r_hi = np.quantile(rest, c["S1_band"])
    real_restore = restoration_day(real, prefix, base, cfg)
    return {"P1_shape_share": float((d <= tau).mean()), "P1_median_distance": float(np.median(d)),
            "P2_days_inside_share": float(((real >= band_lo) & (real <= band_hi)).mean()),
            "S1_range": [float(r_lo), float(r_hi)], "S1_met": bool(r_lo <= real_restore <= r_hi),
            "median_path": np.median(paths, 0).round(2).tolist(),
            "band_lo": band_lo.round(2).tolist(), "band_hi": band_hi.round(2).tolist()}


def s2_flag(cfg, run_id, model, real_bem_ratio, real_cape_ratio):
    f = ROOT / "s2" / f"{run_id}__{model}.npz"
    if not f.exists():
        return None
    z = np.load(f)
    p = cfg["s2"]
    share = float(((z["bem_ratio"] <= p["bem_max"]) & (z["cape_ratio"] >= p["cape_min"])).mean())
    return {"coupled_path_share": share, "fires": share >= p["share"],
            "observed_bem_ratio": real_bem_ratio, "observed_cape_ratio": real_cape_ratio,
            "observed_coupled": bool(real_bem_ratio <= p["bem_max"] and real_cape_ratio >= p["cape_min"])}


def observed_ratios(cfg, streams, run):
    w = event_window(cfg, run["event"], run["onset"])
    col = cfg["streams"][run["stream"]]["column"]
    out = []
    for cp in ("bab_el_mandeb", "cape"):
        s = streams[f"{cp}:{col}"]
        out.append(float(s.loc[w.forecast_dates].mean() / s.loc[w.baseline_dates].mean()))
    return out


def score_all(cfg, streams, thresholds) -> dict:
    """Every registered criterion for every model in paths/, on every run."""
    m = cfg["models"]
    models = [m["primary"], *m["baselines"], *m["others"]]
    runs = {}
    for run in all_runs(cfg):
        s = D.stream(cfg, streams, run["stream"])
        w, _, prefix, base, real = window_inputs(cfg, s, run["onset"], run["event"])
        tau = thresholds["runs"][run["run_id"]]["tau"]
        r = {"run": run, "tau": tau, "baseline_mean": base,
             "real_restoration_day": restoration_day(real, prefix, base, cfg), "models": {},
             "real": real.round(2).tolist(), "dates": [str(x.date()) for x in w.forecast_dates]}
        ob, oc = observed_ratios(cfg, streams, run)
        for k in models:
            p = np.load(PATHS_DIR / f"{run['run_id']}__{k}.npy").astype(float)
            r["models"][k] = score_model(cfg, real, prefix, base, tau, p)
            s2 = s2_flag(cfg, run["run_id"], k, ob, oc)
            if s2:
                r["models"][k]["S2"] = s2
        runs[run["run_id"]] = r
    return runs


def verdict(cfg, runs, model) -> dict:
    """Verdict rule with `model` as the primary model."""
    c = cfg["criteria"]
    bl = cfg["models"]["baselines"]

    def crit(r):
        t = r["models"][model]
        p1 = t["P1_shape_share"] >= c["P1_min_share"]
        p2 = t["P2_days_inside_share"] >= c["P2_min_share_days"]
        p3 = all(t[k] > r["models"][b][k] for b in bl for k in ("P1_shape_share", "P2_days_inside_share"))
        return {"P1_met": p1, "P2_met": p2, "P3_met": p3, "P123_met": p1 and p2 and p3}

    e4 = crit(runs["E4"])
    s3 = {e: crit(runs[e])["P123_met"] for e in ("E1", "E2", "E3")}
    s3_met = sum(s3.values()) >= c["S3_min_events"]
    v = "PASS" if e4["P123_met"] and s3_met else "PARTIAL" if e4["P123_met"] != s3_met else "FAIL"
    t = runs["E4"]["models"][model]
    return {"model": model, "verdict": v, "E4": e4, "S1_E4_met": t["S1_met"], "S2_E4": t.get("S2"),
            "S3": {"per_event": s3, "events_met": int(sum(s3.values())), "met": s3_met},
            "S4_non_tanker": {k: runs["E4_non_tanker"]["models"][model][k]
                              for k in ("P1_shape_share", "P2_days_inside_share")}}
