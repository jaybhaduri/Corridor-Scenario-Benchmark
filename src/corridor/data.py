"""Download, freeze and load the IMF PortWatch chokepoint snapshot."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from .common import SNAPSHOT_DIR, sha256_file

COLUMNS = ["year", "month", "day", "portid", "portname",
           "n_container", "n_dry_bulk", "n_general_cargo", "n_roro", "n_tanker",
           "n_cargo", "n_total"]


def snapshot_path(cfg: dict) -> Path:
    d = cfg["data"]
    return SNAPSHOT_DIR / f"portwatch_chokepoints_{d['history_start']}_{d['history_end']}.csv"


def _query(url: str, params: dict, retries: int = 5) -> dict:
    import requests
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=60)
            r.raise_for_status()
            js = r.json()
            if "error" in js:
                raise RuntimeError(js["error"])
            return js
        except Exception as exc:  # noqa: BLE001
            if attempt == retries - 1:
                raise
            wait = 2 ** attempt
            print(f"  retry {attempt + 1} after error: {exc} (sleep {wait}s)")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def download(cfg: dict) -> pd.DataFrame:
    d = cfg["data"]
    ids = [c["portid"] for c in d["chokepoints"].values()]
    id_list = ",".join(f"'{i}'" for i in ids + [i.upper() for i in ids])
    rows, offset = [], 0
    while True:
        js = _query(d["query_url"], {
            "where": f"portid IN ({id_list})",
            "outFields": ",".join(COLUMNS),
            "orderByFields": "year,month,day,portid",
            "returnGeometry": "false",
            "resultOffset": offset,
            "resultRecordCount": d["page_size"],
            "f": "json",
        })
        feats = js.get("features", [])
        rows.extend(f["attributes"] for f in feats)
        print(f"  fetched {len(rows)} rows")
        if not feats or not js.get("exceededTransferLimit", len(feats) == d["page_size"]):
            break
        offset += len(feats)
    df = pd.DataFrame(rows)
    if df.empty:
        raise RuntimeError("PortWatch returned no rows; check portids in config.")
    df["date"] = pd.to_datetime(dict(year=df.year, month=df.month, day=df.day))
    df["portid"] = df["portid"].str.lower()
    return df


def build_snapshot(cfg: dict, force: bool = False) -> tuple[Path, str]:
    path = snapshot_path(cfg)
    if path.exists() and not force:
        raise FileExistsError(f"{path} exists. The snapshot is frozen; use --force only "
                              "before registration.")
    df = download(cfg)
    # Verify that each portid is the chokepoint we think it is.
    for key, c in cfg["data"]["chokepoints"].items():
        names = df.loc[df.portid == c["portid"], "portname"].unique()
        if len(names) == 0 or not all(c["name_contains"] in n.lower() for n in names):
            raise RuntimeError(f"{key}: portid {c['portid']} has names {names}")
    d = cfg["data"]
    df = df[(df.date >= d["history_start"]) & (df.date <= d["history_end"])]
    df = df.drop_duplicates(["date", "portid"]).sort_values(["portid", "date"])
    out = df[["date", "portid", "portname"] + COLUMNS[5:]].copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False, lineterminator="\n")
    digest = sha256_file(path)
    path.with_suffix(".csv.sha256").write_text(f"{digest}  {path.name}\n")
    return path, digest


def load_streams(cfg: dict, path: Path | None = None) -> dict[str, pd.Series]:
    """Daily series keyed '<chokepoint>:<column>', reindexed to a full daily calendar.
    Missing days are linearly interpolated (count reported in the registration)."""
    path = path or snapshot_path(cfg)
    df = pd.read_csv(path, parse_dates=["date"])
    df["n_total_minus_tanker"] = df["n_total"] - df["n_tanker"]
    d = cfg["data"]
    idx = pd.date_range(d["history_start"], d["history_end"], freq="D")
    out = {}
    for key, c in d["chokepoints"].items():
        sub = df[df.portid == c["portid"]].set_index("date").sort_index()
        for col in ["n_total", "n_tanker", "n_total_minus_tanker"]:
            s = sub[col].astype(float).reindex(idx)
            s.attrs["n_missing"] = int(s.isna().sum())
            s = s.interpolate(limit_direction="both")
            out[f"{key}:{col}"] = s
    return out


def stream(cfg: dict, streams: dict, name: str) -> pd.Series:
    spec = cfg["streams"][name]
    return streams[f"{spec['chokepoint']}:{spec['column']}"]


def synthetic_snapshot(cfg: dict, path: Path, seed: int = 0) -> Path:
    """Fake data with crisis-like drops at each onset. Used only by smoke checks."""
    rng = np.random.default_rng(seed)
    d = cfg["data"]
    idx = pd.date_range(d["history_start"], d["history_end"], freq="D")
    t = np.arange(len(idx))
    rows = []
    for key, c in d["chokepoints"].items():
        lvl = {"bab_el_mandeb": 70.0, "suez": 60.0, "cape": 45.0}[key] * np.ones(len(idx))
        for ev in cfg["events"]:
            k = idx.get_loc(pd.Timestamp(ev["onset"]))
            drop = 0.55 if key != "cape" else 1.35
            lvl[k:] = lvl[k:] * (drop + (1 - drop) * np.exp(-np.arange(len(idx) - k) / 200)) \
                if ev["id"] == "E0" else lvl[k:] * (0.8 if key != "cape" else 1.05)
        weekly = 1 + 0.05 * np.sin(2 * np.pi * t / 7)
        tot = rng.poisson(lvl * weekly)
        tank = rng.binomial(tot, 0.3)
        for i, day in enumerate(idx):
            rows.append({"date": day.strftime("%Y-%m-%d"), "portid": c["portid"],
                         "portname": f"{key} synthetic", "n_container": 0, "n_dry_bulk": 0,
                         "n_general_cargo": 0, "n_roro": 0, "n_tanker": int(tank[i]),
                         "n_cargo": int(tot[i] - tank[i]), "n_total": int(tot[i])})
    pd.DataFrame(rows).to_csv(path, index=False, lineterminator="\n")
    return path
