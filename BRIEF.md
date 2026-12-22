# Can scenario generators cover a Red Sea shipping shock? Findings from one corridor study

Defense.Codes · December 2026 · Not pre-registered; self-scored with a published script

## Bottom line

We scored three scenario generators (PHINN-2, TimesFM 3.0 and TimesFM 2.5) and two simple baselines on how well they covered the 60 days that followed the resumption of Houthi attacks on Saudi-linked shipping (22 July 2026). The scoring used one fixed protocol on public AIS data for the Bab el-Mandeb–Suez–Cape corridor. **No generator passed.**

- **Range.** PHINN-2 was the only model whose 5–95% band held the observed path on more than 80% of days (92%). It expected traffic to stay low; most others expected it to recover.
- **Shape.** A plain resampling baseline matched the path's shape best (46% of paths, against PHINN-2's 20%).
- **Foundation models.** TimesFM 3.0 and 2.5 fell short on both measures, scoring close to the jump-diffusion baseline.

Every scenario path, the data and the scoring code are public, so anyone can check these numbers in about two minutes.

## The study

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

1. **The main error was assuming recovery.** Observed traffic averaged 27 transits a day against 36 before the event. The median paths of TimesFM, the jump-diffusion and the severity-only ablation averaged 34–35. PHINN-2's averaged 28 and the bootstrap's 29. Check what a scenario tool assumes about recovery before relying on its band.
2. **Bigger models were not better.** With the same history as input, TimesFM 3.0 covered E4 less well than resampling 2019–2022 patterns around the first week's level. That is one event: on E3, TimesFM did better than the bootstrap.
3. **Rerouting did not follow this time.** Over the 60 days, Bab el-Mandeb traffic ran at 0.75 of its pre-event mean, and Cape traffic was 0.94 of its own instead of rising. PHINN-2's rerouting flag fired, a false alarm. One possible reason is that much traffic had already diverted in 2023–24; this study does not establish the cause.
4. **Report a stream without tankers.** Tankers reportedly cross with AIS off more often now. The non-tanker stream gives noticeably different scores (PHINN-2 P2 90%, bootstrap P1 65%). Public AIS cannot count Bab el-Mandeb independently, so every result here is about the observable signal only.

## Findings for ML researchers

1. **Calibrate every acceptance gate against noise first.** PHINN-2's topology gate accepted only 2–25% of first-draw paths, because its tolerance (about 2 percentage points at typical severity) was below what count noise alone produces (median 6.6). Raising it to a noise floor stopped the false rerouting alarm but lowered E4 shape coverage to 13.7%. The verdict did not change, and the fix is post-hoc.
2. **The evidence on topology is mixed.** On E4 the full model, with the persistence skeleton and gate, beat the severity-only ablation on both measures (P1 19.9% against 0%, P2 92% against 75%). On E1–E3, which are in-sample, the ablation won on both measures every time. One out-of-sample event cannot settle which pattern holds.
3. **Check that shape descriptors are not degenerate.** At first settings, 2,567 of 2,581 training windows had more troughs than the descriptor could hold, so the trough count carried no information.
4. **Score level, range and shape separately.** The jump-diffusion's band was as wide as PHINN-2's on E4 (about 22 transits) but centred too high, so it covered 60% of days against 92%. The bootstrap was centred well but too narrow. A single score would hide this.
5. **The restoration measure (S1) did not discriminate.** Its 7-day mean includes days before the forecast starts, so the observed "restoration day" was 1 on E1–E4 and every model met S1. It needs redefining before reuse.

## Limits

- One out-of-sample event decides the verdict; this is a first study, not proof.
- Not pre-registered and scored by the authors. Publishing every path and the scorer replaces independent scoring, but not prior registration.
- The authors had already scored other models on E4 before adapting PHINN-2 to this corridor. PHINN-2 was not trained or tuned on E4, but the evaluation was not blind.
- PHINN-2 also saw Suez and Cape traffic; the baselines and TimesFM saw only Bab el-Mandeb.
- E1–E3 are in-sample for PHINN-2 and possibly for TimesFM 3.0.
- PHINN-2's code and weights are not public. Their hashes are published, so a later release can be checked against what was run.

The next step is a second, pre-registered study on a new event or corridor.

## Check it

`python scripts/reproduce.py` checks the data hash and recomputes the thresholds. It regenerates both baselines bit for bit, re-scores all seven arms on all seven runs and writes `results/RESULTS.md`.
