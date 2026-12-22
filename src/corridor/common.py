"""Shared paths, config loading, hashing and date helpers (from the authors' earlier TimesFM evaluation)."""
from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "protocol.toml"
SNAPSHOT_DIR = ROOT / "data"
PATHS_DIR = ROOT / "paths"
RESULTS_DIR = ROOT / "results"


def load_config() -> dict:
    with open(CONFIG, "rb") as f:
        return tomllib.load(f)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=False, default=str) + "\n")


def read_json(path: Path):
    return json.loads(path.read_text())


@dataclass(frozen=True)
class EventWindow:
    """Index arithmetic for one event. Day 0 = onset."""
    event_id: str
    onset: pd.Timestamp
    conditioning_days: int
    horizon_days: int
    baseline_days: int

    @property
    def conditioning_end(self) -> pd.Timestamp:          # inclusive, day 7
        return self.onset + pd.Timedelta(days=self.conditioning_days)

    @property
    def forecast_dates(self) -> pd.DatetimeIndex:         # days 8..67
        start = self.conditioning_end + pd.Timedelta(days=1)
        return pd.date_range(start, periods=self.horizon_days, freq="D")

    @property
    def baseline_dates(self) -> pd.DatetimeIndex:          # days -90..-1
        return pd.date_range(self.onset - pd.Timedelta(days=self.baseline_days),
                             self.onset - pd.Timedelta(days=1), freq="D")

    @property
    def conditioning_dates(self) -> pd.DatetimeIndex:      # days 0..7
        return pd.date_range(self.onset, self.conditioning_end, freq="D")


def event_window(cfg: dict, event_id: str, onset: str) -> EventWindow:
    return EventWindow(event_id, pd.Timestamp(onset),
                       cfg["generation"]["conditioning_days"],
                       cfg["generation"]["horizon_days"],
                       cfg["topology"]["baseline_days"])


def all_runs(cfg: dict) -> list[dict]:
    """Every forecast run: scored events (E1-E4) on the primary stream, E4 on the
    non-tanker stream (S4), and the E4 onset sensitivity runs."""
    runs = []
    for ev in cfg["events"]:
        if ev["role"] == "calibration":
            continue
        runs.append({"run_id": ev["id"], "event": ev["id"], "onset": ev["onset"],
                     "stream": "primary", "role": ev["role"]})
    e4 = next(e for e in cfg["events"] if e["id"] == "E4")
    runs.append({"run_id": "E4_non_tanker", "event": "E4", "onset": e4["onset"],
                 "stream": "non_tanker", "role": "S4"})
    for s in cfg.get("sensitivity", []):
        runs.append({"run_id": s["id"], "event": s["base"], "onset": s["onset"],
                     "stream": "primary", "role": "sensitivity"})
    return runs


def seed_for(cfg: dict, run_id: str, model: str) -> np.random.SeedSequence:
    tag = int(hashlib.sha256(f"{run_id}|{model}".encode()).hexdigest()[:8], 16)
    return np.random.SeedSequence([cfg["study"]["base_seed"], tag])
