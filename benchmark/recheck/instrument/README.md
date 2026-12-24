# C4 instrument scans

These three complete single-axis scans test familiar measurement methods on new specimens and experiments. We selected traceable records before examining response distributions, predictions, audits or scores. We excluded Hahn's copper expansion table because it was already in the archive. The three-circuit impedance example fell below 160 distinct conditions after excluding repeats from the count.

| File | Experiment | Input | Target | Conditions | Absolute tolerance |
|---|---|---|---|---:|---:|
| `selenate_xas.csv` | APS sodium selenate transmission, 2008 | Energy (eV) | Optical depth, ln(I₀ / Iₜ) | 469 | 0.05 |
| `resonator36.csv` | Keysight stripline resonator, 2019 | Frequency (Hz) | Transmission, 20 log₁₀(∣S₂₁∣) in dB | 401 | 1.00 dB |
| `mcpeak_al.csv` | McPeak et al. aluminum film, 2015 | Wavelength (μm) | Extinction coefficient k | 297 | 0.20 |

We set these research tolerances in physical units before building the tables or scoring. Optical depth and extinction use the earlier thresholds. A 0.05 optical-depth change corresponds to roughly 5% relative transmission change. A 1 dB difference corresponds to an amplitude ratio of about 1.122. Engineering acceptance remains untested.

## Sources and preparation

**Sodium selenate.** The [XrayLarch XDI file](https://github.com/xraypy/xraylarch/blob/0ff7f09a24d465a3719f6988f0c725faeefa5cab/examples/xafsdata/se_na2so4_rt.xdi) identifies Na₂SeO₄ powder on six layers of tape at room temperature, measured at the selenium K edge on APS beamline 13-BM-D on April 10, 2008. This scan is independent of the copper foil, NiO and fluorescence records. We computed optical depth from incident and transmitted counts at each energy, withholding both counts and acquisition time from the predictor.

**Stripline resonator.** The [36 mm two-port sweep](https://github.com/scikit-rf/scikit-rf/blob/8f2b856e90878b58c372733b71ad2e5476e61735/doc/source/examples/qfactor/data/resonator_36mm.s2p) and [experimental notes](https://github.com/scikit-rf/scikit-rf/blob/8f2b856e90878b58c372733b71ad2e5476e61735/doc/source/examples/qfactor/Finding_Dk_Df_from_resonance_fitting.ipynb) document a Keysight N5242A measurement on September 13, 2019. We calculated the transmission magnitude from the real and imaginary parts of the exported S₂₁, corresponding to S₄₃ on the instrument. We kept the entire frequency range, withholding phase, other ports and other samples.

**Aluminum film.** [McPeak et al., *ACS Photonics* (2015)](https://doi.org/10.1021/ph5004237) report a template-stripped film thermally evaporated at 150 Å/s. We used wavelength and extinction coefficient from the [optical constants database](https://github.com/polyanskiy/refractiveindex.info-database/blob/e6d15e364f70de1cad8a96a20f75689f2fba8b21/database/data/main/Al/nk/McPeak.yml) (CC0), excluding the accompanying refractive index.

The first two archives do not establish whether skipping settings would save proportional time. The third may include simultaneous channels and uses optical inversion. Query counts cannot establish savings in sample preparation, instrument runs or labor. Applications that must capture every narrow resonance or absorption edge need a separate coverage criterion beyond the overall error fraction.

## Rebuild

Run `python3 -B sources.py` here to fetch pinned revisions, or `python3 -B sources.py --offline` with cached originals. The script checks SHA-256 for sources and outputs, finite values, row counts and unique coordinates. It sorts by input and averages matching readings. All three scans have unique inputs. Targets retain 12 significant digits to limit platform differences in logarithms. Raw scans and derived tables stay local.
