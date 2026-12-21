# Can scenario generators cover a Red Sea shipping shock? Findings from one corridor test

Defense.Codes · December 2026 · Not pre-registered; self-scored with a published script

## Bottom line

We scored five scenario generators on how well they covered the 60 days that followed the resumption of Houthi attacks on Saudi-linked shipping (22 July 2026). The scoring used one fixed protocol on public AIS data for the Bab el-Mandeb–Suez–Cape corridor. **No model passed.** None got both the size and the shape of the disruption right:

- **Range.** The PHINN-2 generator was the only model whose 5–95% band held the observed path on more than 80% of days (92%).
- **Shape.** A plain resampling baseline matched the path's shape best (46% of paths, against PHINN-2's 20%).
- **Foundation models.** TimesFM 3.0 and 2.5 scored lowest on both measures.

Every scenario path, the data and the scoring code are public, so anyone can check these numbers in about two minutes.

## The test

- **Data:** IMF PortWatch daily AIS transit counts at Bab el-Mandeb, Suez and the Cape of Good Hope, 2019 to 30 September 2026.
- **Task:** each model sees history up to day 7 after onset and generates 1,000 paths for days 8–67.
- **Primary event:** E4, 22 July 2026. It is out of sample for PHINN-2, whose training ends on 30 June 2026.
- **Supporting events:** E1 (6 Jul 2025, two bulk carriers sunk), E2 (10 Oct 2025, ceasefire pause) and E3 (28 Feb 2026, Iran war and Hormuz closure). These are in-sample for PHINN-2.
- **P1, shape coverage:** share of paths whose topological fingerprint (0-dimensional persistence of the smoothed path) matches the real 60 days. The match threshold is set from the November 2023 onset and a per-run count-noise floor. Pass mark 20%.
- **P2, path coverage:** share of real days inside the model's 5–95% band. Pass mark 80%.
- **P3:** beat both baselines (a mean-reverting jump-diffusion and a pre-2023 block bootstrap) on P1 and P2.

## Results on E4

| Model | P1 shape (≥ 20%) | P2 band (≥ 80%) | Verdict* |
|---|---|---|---|
| PHINN-2 (as specified) | 19.9% | **91.7%** | FAIL |
| PHINN-2, gate fix (post-hoc) | 13.7% | **93.3%** | FAIL |
| PHINN-2 severity-only ablation | 0.0% | 75.0% | PARTIAL |
| Block bootstrap (2019–22) | **46.4%** | 70.0% | baseline |
| Jump-diffusion | 0.0% | 60.0% | baseline |
| TimesFM 3.0 | 1.4% | 61.7% | FAIL |
| TimesFM 2.5 | 2.5% | 68.3% | FAIL |

\*PASS needs P1–P3 on E4 and on at least 2 of E1–E3; PARTIAL means exactly one of the two holds.

## Findings for planners

1. **Use generators for range, not for prediction.** PHINN-2 widened its band once the first week showed a 23% drop, and that is why it covered E4. No model predicted the day-to-day pattern that followed.
2. **Bigger models were not better.** On identical inputs, TimesFM 3.0 covered E4 worse than resampling 2019–2022 history. Generic time-series AI needs the same scrutiny as any other forecasting tool.
3. **Rerouting is not automatic.** Over the 60 days, Bab el-Mandeb traffic ran at 0.75 of its pre-event mean and Cape traffic fell to 0.94 instead of rising. PHINN-2's rerouting flag fired in its original form, which was a false alarm. After the 2023–24 diversion, the corridor's baseline has changed.
4. **Report a stream without tankers.** Tankers increasingly cross with AIS off. The non-tanker stream gives noticeably different scores (PHINN-2 P2 90%, bootstrap P1 65%). Public AIS cannot count Bab el-Mandeb independently, so every result here is about the observable signal only.

## Findings for ML researchers

1. **Calibrate every acceptance test against noise first.** PHINN-2's topology gate rejected most paths: its tolerance (about 2 percentage points) was below what count noise alone produces (median 6.6). Fixing it made the restoration-time and coupling outputs sensible but lowered E4 shape coverage. It does not change the verdict, and we report it as post-hoc.
2. **The severity model, not topology, did the useful work.** The extreme-value severity draw is what widened PHINN-2's band. Its shape skeleton added no measurable skill on E4. The simpler severity-only version did better in-sample (it meets P1–P3 on 2 of 3 events) but scored 0% on shape on E4: a warning about trusting in-sample robustness.
3. **Check that shape descriptors are not degenerate.** At first settings, every training window hit the maximum number of troughs, so the descriptor carried no information.
4. **Score size and shape together.** A wide band scores well on coverage and fails on shape, and a narrow resampler does the reverse. Pairing P1 with P2 makes that trade-off visible.

## Limits

- One out-of-sample event decides the verdict; this is a first test, not proof.
- Not pre-registered and scored by the authors. Publishing every path and the scorer replaces independent scoring, but not prior registration.
- E1–E3 are in-sample for PHINN-2 and possibly for TimesFM 3.0.
- PHINN-2's code and weights are not public. Their hashes are published, so a later release can be checked against what was run.

The next step is a second, pre-registered test on a new event or corridor.

## Check it

`python scripts/reproduce.py` checks the data hash and recomputes the thresholds. It regenerates both baselines bit for bit, re-scores all seven arms on all seven runs and writes `results/RESULTS.md`.
