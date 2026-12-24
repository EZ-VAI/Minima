# Reproducing the 26.69% result

This is a scoring replay of the second historical panel. It uses archived counts to rerun budget selection and calculate savings for the hackathon algorithm (C4) and its predecessor (C3). It takes seconds offline with Python 3.10 or later. Run both commands from the repository root.

```sh
python3 -B benchmark/reproduce.py
python3 -B -m unittest discover -s benchmark -v
```

The 12 studies were held out of C4 training. The developers knew which studies were being evaluated. Each start used a different set of 48 initial readings. Each query revealed the archived mean at one distinct setting. The tolerances below were preset research assumptions. Instrument time, financial cost and prospective performance remain untested.

## What the replay shows

| Measure | Result |
| --- | ---: |
| C4 credited savings with the recorded draws | 26.69% |
| C4 expected savings over fresh audit draws | 25.38% |
| C3 credited savings on the same starts | 19.89% |
| Best fixed C4 budget in hindsight, expected | 23.64% |
| Expected gain from choosing the budget | +1.73 percentage points |
| C4 releases passing the audit | 61 of 120 |
| Unsafe C4 releases in these replays | 0 of 120 |
| Coverage of forecast intervals for expected savings | 92 of 120 (76.67%) |

Five studies saved nothing. C4 missed both targets of 30% savings and 80% coverage. Dropping one study at a time and reselecting the best fixed budget changes the expected gain to between −2.11 and +3.23 percentage points. This sensitivity check gives no guarantee of improvement on a new study. The 120 starts reuse 12 studies.

## What can be verified

[receipts.csv](receipts.csv) contains 720 rows. Each of the 12 studies has 10 starts, two policies and three candidate routes. The replay uses the absolute-tolerance evaluation only. The individual measurements and fitted predictions stay out of the file.

The CSV is a projection of the original pilot, pool and score records. At export, we verified the archived file digests, pilot and audit draws, disjoint measurement budgets, and the correspondence of planned pools and scored predictions. We compared each of the 720 reconstructed results with its archived score. Readers can independently recompute **selection, risk thresholds, billing and aggregation** here. They must take the forecasts and error counts as inputs. For the selected C4 route on each start, the [optional refit](recheck/README.md) can recompute the decisions and counts using the original study inputs. This replay cannot establish when a forecast was made or whether each underlying prediction was correctly classified.

### One example

Read the first three rows of the CSV. The dilution run with seed 870100 forecasts returns of 27.78%, 31.30% and 29.04%. C4 picks the small batch. Of 270 conditions, it measures 48 initially and 22 more before proposing a pool of 190. All 30 audit readings pass. It buys the 10 outstanding conditions outside the pool. The bill is 110 readings. Of the 160 skipped predictions, none exceeded tolerance, so this run earns 160/270, or 59.26%.

### Selection and accounting

1. The CSV identifies each case by `version`, `study` and `seed`. The seed equals 870100 + 100 times the zero-based study index below + the zero-based start index. Every `route` has a `forecast` made at the pilot stage. Values are fractions. C3 picks the highest forecast. C4 prefers the small batch when it trails a winning dense batch by at most 1.2 percentage points. It then prefers immediate audit if that route is within 0.6 points of the choice or every forecast is below 1.2%.
2. Only the selected route counts. After `extra` additional measurements, the proposed `pool` is fixed. Of these predictions, `audit` settings are sampled uniformly without replacement. The audit passes if `audit_errors` is at most `allowed`. A rejection incurs full measurement. A pass skips the pool minus the audit. The script checks that `paid` equals total settings minus skipped settings.
3. The archived `pool_errors` is a retrospective count for the entire pool, including audited errors. The selector never sees it. An accepted run with more than 10% errors **among skipped settings** receives zero credit. Otherwise the credited fraction is skipped settings divided by all settings. We average starts within each study, then give each study equal weight.
4. Expected savings integrate the same score over every uniform audit draw, holding the pool and its errors fixed. The forecast coverage check asks whether this expectation falls within 18 percentage points of the chosen forecast.

### Why the audit threshold matters

For a pool of M predictions with K errors and an audit of m settings, the sampled error count H is hypergeometric. Let q = floor((M − m) / 10) and allow at most e audit errors. An unsafe release occurs when H ≤ e and K − H > q. Its probability peaks at K = e + q + 1. Up to this point the event amounts to leaving too many errors in the remainder. Beyond it the event amounts to passing the audit. Marking one more prediction as erroneous can only increase the first probability and decrease the second.

The script checks that this maximum probability is at most 5% for each candidate route. The guarantee concerns the joint event of passing and leaving too many errors under a **single fresh, uniform audit after selection**. It says nothing about the error probability conditional on passing, or the accuracy of one specific prediction.

## Study sources and tolerances

The linked studies and data belong to their respective providers. Their terms apply separately from the code license. The CSV contains the team's evaluation statistics only.

| Study | Original source | Settings | Absolute tolerance | C4 observed |
| --- | --- | ---: | ---: | ---: |
| dilution | [Wang et al., enthalpy of dilution via NIST/TRC](https://github.com/usnistgov/thermoML/blob/bfbc03ed7c9dfa144d11bc4925eca5ccf4723cfd/ThermoML%20example%20files/legacy%20format/prior%20names/2005wanxu3.xml) | 270 | 0.005 kJ/mol | 51.56% |
| magnet_3e6 | [Princeton MagNet, core loss](https://doi.org/10.1109/TPEL.2023.3291084) | 503 | 20 kW/m³ | 18.79% |
| turning_ra | [AISI 12L14 surface roughness](https://doi.org/10.5281/zenodo.18815900) | 180 | 0.1 μm | 0.00% |
| methane_cv | [Younglove, methane heat capacity](https://doi.org/10.6028/jres.078A.023) via [experimental compilation](https://doi.org/10.5281/zenodo.15170798) | 283 | 2 J/(mol·K) | 49.15% |
| co2_water | [Abd & Abushaikha, AquaSolDB v2.1](https://doi.org/10.5281/zenodo.23470595), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 2,169 | 0.05 mol/kg | 0.00% |
| carbonate_vle | [Goldberg, Herdegen & Braeuer, binary carbonate vapor–liquid equilibria](https://doi.org/10.1021/acs.jced.6c00429), [research use only](https://github.com/Profbraeuer/Vapor-Liquid-equilibrium-modelling/tree/f9bea3bdce8c18fb1b07349c689212c0866e2b86) | 188 | 1 K | 0.00% |
| quake_accel | [Joyner & Boore, strong ground motion](https://stat.ethz.ch/R-manual/R-devel/library/nlme/html/Earthquake.html) | 176 | 0.02 g | 0.00% |
| gibraltar_pressure | [Gibraltar Airport weather station](https://gt.rstudio.com/reference/gibraltar.html) | 1,431 | 1 hPa | 49.50% |
| norway_c14 | [Nydal & Lövseth, atmospheric radiocarbon](https://doi.org/10.2172/461185) | 619 | 10‰ | 0.00% |
| mcpeak_al | [McPeak et al., aluminum film extinction coefficient](https://doi.org/10.1021/ph5004237) | 297 | 0.20 | 61.68% |
| resonator36 | [Keysight, transmission magnitude](https://github.com/scikit-rf/scikit-rf/blob/8f2b856e90878b58c372733b71ad2e5476e61735/doc/source/examples/qfactor/data/resonator_36mm.s2p) | 401 | 1 dB | 32.77% |
| selenate_xas | [APS, sodium selenate optical depth](https://github.com/xraypy/xraylarch/blob/0ff7f09a24d465a3719f6988f0c725faeefa5cab/examples/xafsdata/se_na2so4_rt.xdi) | 469 | 0.05 | 56.82% |
