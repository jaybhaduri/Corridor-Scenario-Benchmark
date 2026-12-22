# Corridor Scenario Benchmark: Bab el-Mandeb–Suez–Cape, 2025–2026

Scenario generators scored on how well they cover real 60-day shipping disruptions in the Red Sea corridor, using public AIS transit data. Seven model arms (three generators, two PHINN-2 variants and two baselines), seven runs, 1,000 paths each, all scored by the same script.

**Read the findings in [BRIEF.md](BRIEF.md).** Full tables: [results/RESULTS.md](results/RESULTS.md).

> **Not pre-registered.** Data, events, thresholds, baselines and criteria follow a protocol written in October 2026, and PHINN-2's method was fixed before it forecast the out-of-sample event. The authors had already scored other models on that event, so the evaluation was not blind. Nothing was filed with an external registry, and the authors did the scoring. Every path and the scorer are published so the scores can be checked.

## Reproduce (CPU, about 2 minutes)

```
pip install -r requirements.txt
python scripts/reproduce.py
python -m pytest -q
```

`reproduce.py` checks the data snapshot's SHA-256, recomputes the match thresholds from scratch, regenerates both baselines and checks them bit for bit against `paths/`, then scores every model and writes `results/scores.json`, `results/RESULTS.md` and `figures/`.

## What is here

| Path | Contents |
|---|---|
| `data/` | IMF PortWatch daily chokepoint transits, 2019-01-01 to 2026-09-30, with its SHA-256 |
| `config/protocol.toml` | Events, onset dates, windows, fingerprint, thresholds, baselines, criteria |
| `src/corridor/` | Data loader, topological fingerprint, baselines, scoring and verdict rule |
| `paths/` | `<run>__<model>.npy`: 1,000 × 60 daily Bab el-Mandeb transit paths for every run and model |
| `s2/` | Per-path Bab el-Mandeb and Cape 60-day ratios for PHINN-2's coupling flag (S2) |
| `results/` | Thresholds, scores, the generated results table, and `phinn2_hashes.json` |
| `tests/` | Sanity checks on the metric (persistence, Wasserstein, noise floor) |

**Runs:** E1 (2025-07-06), E2 (2025-10-10), E3 (2026-02-28), E4 (2026-07-22, primary), E4 on the non-tanker stream, and E4 with onset moved to 5 and 20 July. E0 (2023-11-19) only sets the match threshold.

**Models:**

| Key | Model | Notes |
|---|---|---|
| `phinn2` | PHINN-2 (extreme-value severity, persistence skeleton, Student-t flow, verifier) | Primary model. Training cutoff 2026-06-30 |
| `phinn2_gatefix` | PHINN-2 with its topology gate's tolerance raised to a noise floor | Post-hoc, exploratory |
| `phinn2_sev_only` | PHINN-2 with the skeleton replaced by severity alone | Ablation |
| `jump_diffusion` | Mean-reverting jump-diffusion on log transits, fitted to the last 365 days | Baseline |
| `block_bootstrap` | 7-day blocks of transit ratios from 2019–2022, scaled to days 0–7 | Baseline |
| `timesfm`, `timesfm25` | TimesFM 3.0 and 2.5, univariate, one-day ancestral sampling | Reference |

Each model received only the history up to day 7 after onset. PHINN-2 also saw Suez and Cape, so its inputs are not identical to the others'. PHINN-2's code and trained weights are not public; `results/phinn2_hashes.json` holds their SHA-256 so a later release can be checked against the paths here.

## Criteria

- **P1:** share of paths whose fingerprint is within τ of the real 60 days. τ = max(half the E0 distance, a 90th-percentile count-noise floor for that run). Pass ≥ 20%.
- **P2:** share of real days inside the 5–95% band. Pass ≥ 80%.
- **P3:** beat both baselines on P1 and P2.
- **S1:** observed restoration time (7-day mean back to 80% of the pre-event mean) inside the 10–90% range. It did not discriminate here: see the brief.
- **S2:** coupling flag (PHINN-2 only).
- **S3:** P1–P3 on at least 2 of E1–E3.
- **S4:** P1 and P2 on the non-tanker stream.
- **Verdict:** PASS = P1–P3 on E4 and S3; PARTIAL = one of the two; FAIL = neither.

## Data and licences

- **Code:** Apache License 2.0 (`LICENSE`).
- **Data:** IMF PortWatch (IMF and University of Oxford), daily chokepoint transit calls derived from satellite AIS, as published on the PortWatch ArcGIS service and downloaded on 2 December 2026. Redistributed here unchanged except for column selection, with attribution, for research. Use of the data is governed by the IMF's terms of use. Ask the IMF before any commercial reuse. No endorsement by the IMF is implied.
- **TimesFM paths:** outputs of Google's TimesFM 3.0 (`timesfm-non-commercial-license-v1.0` weights) and TimesFM 2.5 (Apache-2.0).
- **Brief and results text:** CC BY 4.0.
