# Could linear interpolation handle the demo curve?

This is an exploratory control on one archived aluminum spectrum. It was designed after seeing the C4 results. It tests how much a simple interpolator can explain on this particular curve.

From the repository root run the following with Python 3.10 or newer. The script needs only the standard library.

```sh
python3 -B baseline/interpolate.py
```

### What the script does

1. Use the same ten sets of 48 initial measurements as the C4 McPeak replay, one set per run. Wavelengths are known for every row.
2. Add 25 wavelengths one at a time. Choose the wavelength farthest from its nearest measured wavelength. Recompute distances after each choice, breaking ties by lowest row index. Decimal arithmetic preserves the listed wavelength spacing.
3. Use piecewise linear interpolation between the 73 measured points. Extend an endpoint value outside the measured range. Freeze all 224 predictions.
4. Check 30 predictions sampled uniformly without replacement. If any absolute error is greater than 0.20 in the extinction coefficient, measure every remaining point. Otherwise retain the other 194 predictions.
5. Score all predictions against the archive **after** the decision. Separately, perturb one audited response in each run to test fallback to all 297 measurements. Fault tests are excluded from the results.

### What the audit controls

With 194 readings left unmeasured, at least 20 misses would violate the 10% limit. A zero-miss audit can release an unacceptable remainder only if all misses escape the audit. For a fixed table and fixed predictions, the worst case is exactly 20 misses in the 224-point pool. The chance of missing all of them in a fresh uniform draw of 30 is

$$
\frac{\binom{204}{30}}{\binom{224}{30}} \approx 0.049009.
$$

The code finds the smallest audit size meeting a 5% limit for this zero-miss rule. The bound concerns the joint event of release and more than 10% misses in the unmeasured remainder. It gives no conditional guarantee among released tables or for any individual prediction. The script uses separate deterministic audit seeds for reproducibility. A prospective test would need a fresh random draw after freezing the predictions.

### Reading the result

All ten runs count 103 measured values, including the audit. In this archive all 224 frozen predictions per run fall within the stated tolerance, so every possible audit sample passes. The ten runs share a single smooth curve. Their pilot points and tolerance match C4, while this control fixes the extra budget, uses a different selection rule and offers every remaining prediction for audit. C4 can also measure points outside its proposed pool. The exercise cannot establish comparative performance on new studies, and reading fewer archived wavelengths need not reduce instrument time.

### Inputs

- [McPeak et al., *ACS Photonics* 2 (2015), 326–333](https://doi.org/10.1021/ph5004237) measured a template-stripped aluminum film. The source [refractiveindex.info record](https://github.com/polyanskiy/refractiveindex.info-database/blob/e6d15e364f70de1cad8a96a20f75689f2fba8b21/database/data/main/Al/nk/McPeak.yml) specifies [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The file `mcpeak_al.csv` contains wavelength in micrometers and the corresponding dimensionless extinction coefficient (column `y`). We omit refractive index and sort by wavelength.
- `pilots.csv` contains the ten original C4 absolute-tolerance pilot sets for this study. Indices are zero-based after sorting. Rows reproduce `random.Random(seed).sample(range(297), 48)` for seeds 871000 through 871009 in CPython 3.13. The replay uses the recorded indices directly. Both input files are checked against their SHA-256 digests after normalizing line endings.

## Twelve-study control

After seeing the competition results, we extended the control to the full panel. We picked one rule for scalar inputs and one rule for multiple inputs. Neither was tuned on an independent validation panel. The methods use the same 48 pilot indices as C4, the same tolerances, and the same ceiling on the probability of a bad release.

- Take the small batch on every study, 10% of the remaining points rounded to the nearest integer, capped at 128. Choose points by farthest-first coverage.
- For a single coordinate, use the interpolation rule above. For multiple coordinates, scale each coordinate to its full known range and take an inverse squared distance weighted mean over all measured responses.
- Audit the whole remaining pool using the smallest fixed sample that certifies a zero-miss threshold. A failure costs the entire table. If the pool has M points and K misses, qualifying requires that all misses be outside the sample **and** at most 10% of the remainder be misses. We calculate this expectation exactly for each start.

Run `python baseline/panel.py` after [preparing the tables](../benchmark/recheck/README.md). The program uses no C4 forecast or training records.

| Method on the 12 archived studies | Expected readings saved |
|---|---:|
| Simple control above | 11.24% |
| C4 with the small batch on every study | 23.64% |
| C4 with learned batch selection | 25.38% |

These are equal-study means over the same starts, averaging over audit draws. The alternative changes the predictor, sampling strategy, candidate pool and audit rule together. It can reject an entire pool when C4 certifies a subset. The difference therefore cannot be attributed to a single component. We report the control as exploratory and would evaluate stronger domain-specific baselines before claiming an advantage on a new application.
